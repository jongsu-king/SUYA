"""NOAA ERDDAP 격자 데이터: OISST(수온·편차·해빙), SMOS·SMAP(표층 염분), MUR(고해상도 수온)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from ..db import Measurement, Store, iso
from ..gridutil import Grid, grid_from_triples, sample_nearest
from ..http import FetchError, Fetcher, NoData, RateLimited, short_body
from ..i18n import join, msg
from ..locations import OCEAN_LOCATIONS
from .base import CollectResult, Context, finite, to_iso_utc

PFEG = "https://coastwatch.pfeg.noaa.gov/erddap"
COASTWATCH = "https://coastwatch.noaa.gov/erddap"
GRID_TIMEOUT = 240.0
BACKFILL_DAYS = 7
BACKFILL_PER_RUN = 3


@dataclass(frozen=True)
class LayerSpec:
    layer: str
    variable: str
    unit: str
    low: float
    high: float


@dataclass(frozen=True)
class GriddedProduct:
    source: str
    base: str
    dataset: str
    kind: str
    z: str
    lat_range: tuple[float, float]
    lon_range: tuple[float, float]
    stride: int
    layers: dict[str, LayerSpec]


OISST = GriddedProduct(
    source="oisst",
    base=PFEG,
    dataset="ncdcOisst21NrtAgg_LonPM180",
    kind="analysis",
    z="[(0.0)]",
    lat_range=(-89.875, 89.875),
    lon_range=(-179.875, 179.875),
    stride=2,
    layers={
        "sst": LayerSpec("oisst_sst", "sea_water_temperature", "°C", -3.0, 40.0),
        "anom": LayerSpec("oisst_anom", "sst_anomaly", "°C", -15.0, 15.0),
        "ice": LayerSpec("oisst_ice", "sea_ice_fraction", "fraction", 0.0, 1.0),
    },
)
SSS_VALID = (28.0, 37.0)
SMOS = GriddedProduct(
    source="smos",
    base=COASTWATCH,
    dataset="noaacwSMOSsss3day",
    kind="satellite",
    z="[(0.0)]",
    lat_range=(-89.875, 89.875),
    lon_range=(-179.875, 179.875),
    stride=2,
    layers={"sss": LayerSpec("smos_sss", "sea_water_salinity", "PSU", *SSS_VALID)},
)
SMAP = GriddedProduct(
    source="smap",
    base=COASTWATCH,
    dataset="noaacwSMAPsssDaily",
    kind="satellite",
    z="[(0.0)]",
    lat_range=(-89.875, 89.875),
    lon_range=(-179.875, 179.875),
    stride=2,
    layers={"sss": LayerSpec("smap_sss", "sea_water_salinity", "PSU", *SSS_VALID)},
)
MUR = GriddedProduct(
    source="mur",
    base=PFEG,
    dataset="jplMURSST41",
    kind="analysis",
    z="",
    lat_range=(-89.99, 89.99),
    lon_range=(-179.99, 180.0),
    stride=1,
    layers={
        "analysed_sst": LayerSpec("mur_sst", "sea_water_temperature", "°C", -3.0, 40.0),
        "analysis_error": LayerSpec("mur_err", "sst_uncertainty", "°C", 0.0, 10.0),
        "sea_ice_fraction": LayerSpec("mur_ice", "sea_ice_fraction", "fraction", 0.0, 1.0),
    },
)
PRODUCTS = {p.source: p for p in (OISST, SMOS, SMAP, MUR)}

MAP_LAT = (-89.875, -40.125)


def griddap_url(base: str, dataset: str, query: str) -> str:
    return f"{base}/griddap/{dataset}.json?{quote(query, safe='(),:-._')}"


def parse_table(payload: dict) -> list[dict]:
    table = payload["table"]
    columns = table["columnNames"]
    return [dict(zip(columns, row)) for row in table["rows"]]


async def fetch_rows(fetcher: Fetcher, url: str, timeout: float = 90.0) -> list[dict]:
    response = await fetcher.request("GET", url, timeout=timeout)
    text = response.text
    if response.status_code >= 400:
        lowered = text.lower()
        if "no matching results" in lowered or "outside of the variable" in lowered:
            raise NoData(msg("해당 조건의 데이터가 없습니다"))
        raise FetchError(f"ERDDAP HTTP {response.status_code}: {short_body(response, 180)}")
    return parse_table(response.json())


def _clamp(value: float, bounds: tuple[float, float]) -> float:
    return max(bounds[0], min(bounds[1], value))


async def latest_time(fetcher: Fetcher, product: GriddedProduct) -> str:
    rows = await fetch_rows(fetcher, griddap_url(product.base, product.dataset, "time[(last)]"))
    return rows[0]["time"]


async def times_between(fetcher: Fetcher, product: GriddedProduct, start: str, end: str) -> list[str]:
    """start부터 end까지 원천에 있는 시각 목록. 프로그램이 꺼져 있던 날이나 서버가 멈췄던 날을 찾을 때 씁니다."""
    query = f"time[({start}):1:({end})]"
    return [row["time"] for row in await fetch_rows(fetcher, griddap_url(product.base, product.dataset, query))]


def missing_times(available: list[str], previous: str, latest: str) -> list[str]:
    """previous 뒤에 원천에 생긴 시각을 오래된 순으로 돌려줍니다. 최근 BACKFILL_DAYS개까지만 채웁니다."""
    newest = to_iso_utc(latest)
    times = {to_iso_utc(value) for value in available} | {newest}
    return sorted(value for value in times if previous < value <= newest)[-BACKFILL_DAYS:]


def lookback_start(latest: str) -> str:
    """늦게 올라온 시각을 찾을 범위의 시작: 최신 시각에서 BACKFILL_DAYS일 앞."""
    newest = datetime.strptime(to_iso_utc(latest), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return iso(newest - timedelta(days=BACKFILL_DAYS))


def stored_times(store: Store, product: GriddedProduct, since: str) -> set[str]:
    """since부터 저장돼 있는 격자의 시각. 제품의 첫 레이어로 봅니다."""
    layer = next(iter(product.layers.values())).layer
    recent = store.grid_history(layer, limit=BACKFILL_DAYS * 2)
    return {entry["valid_time"] for entry in recent if entry["valid_time"] >= since}


def late_times(available: list[str], stored: set[str], since: str, previous: str) -> list[str]:
    """since부터 previous 앞까지 원천에는 있는데 저장되지 않은 시각. 원천이 순서를 어겨 뒤늦게 올린 날입니다."""
    times = {to_iso_utc(value) for value in available}
    return sorted(value for value in times if since <= value < previous and value not in stored)


def build_grid_query(product: GriddedProduct, time_value: str) -> str:
    lat = f"[({MAP_LAT[0]}):{product.stride}:({MAP_LAT[1]})]"
    lon = f"[({product.lon_range[0]}):{product.stride}:({product.lon_range[1]})]"
    return ",".join(f"{var}[({time_value})]{product.z}{lat}{lon}" for var in product.layers)


def rows_to_grids(product: GriddedProduct, rows: list[dict], time_value: str) -> list[Grid]:
    grids = []
    for variable, spec in product.layers.items():
        triples, rejected = [], 0
        for row in rows:
            value = finite(row.get(variable))
            if value is not None and not spec.low <= value <= spec.high:
                value = None
                rejected += 1
            triples.append((row["latitude"], row["longitude"], value))
        meta = {"rejected_out_of_range": rejected, "valid_range": [spec.low, spec.high]}
        grids.append(grid_from_triples(spec.layer, to_iso_utc(time_value), spec.unit, triples, meta))
    return grids


async def collect_product(ctx: Context, product: GriddedProduct) -> CollectResult:
    """새 시각을 받습니다. 지난 실행 뒤로 하루 넘게 비었으면 빠진 날을 오래된 순으로 채웁니다.

    한 번에 BACKFILL_PER_RUN개까지 받고 나머지는 backlog로 넘겨 곧 이어받습니다. 토큰은 받은 시각까지만
    나아가므로 중간에 끊겨도 날이 빠지지 않고, 그 뒤 날을 받으면 고장 난 하루가 수집을 막지도 않습니다.
    원천이 앞선 날을 뒤늦게 올리기도 해서, 최근 BACKFILL_DAYS일 안에 원천에는 있고 저장되지 않은 날도 받습니다.
    그런 날을 받지 못해도 실행은 실패로 치지 않고 다음 실행에서 다시 받습니다.
    """
    time_value = await latest_time(ctx.fetcher, product)
    data_time = to_iso_utc(time_value)
    token_key = f"token:{product.source}"
    previous = ctx.store.kv_get(token_key)

    pending = [] if previous == data_time else [data_time]
    if previous:
        since = lookback_start(data_time)
        try:
            available = await times_between(ctx.fetcher, product, min(previous, since), data_time)
        except RateLimited:
            raise
        except FetchError:
            available = []
        late = late_times(available, stored_times(ctx.store, product, since), since, previous)
        fresh = missing_times(available, previous, data_time) if previous < data_time else pending
        pending = late + fresh
    if not pending:
        return CollectResult(data_time=data_time, unchanged=True, message=msg("원천 갱신 없음"))
    todo, later = pending[:BACKFILL_PER_RUN], pending[BACKFILL_PER_RUN:]

    total, summaries, done, filled, failed, token = 0, [], 0, 0, {}, previous
    for when in todo:
        try:
            rows, summaries = await _collect_time(ctx, product, when)
        except RateLimited:
            raise
        except FetchError as exc:
            failed[when] = exc
            continue
        total += rows
        done += 1
        if previous and when < previous:
            filled += 1
        if token is None or when > token:
            token = when
            ctx.store.kv_set(token_key, when)
    if todo[-1] in failed and (previous is None or todo[-1] > previous):
        raise failed[todo[-1]]

    note = join(*summaries)
    filled += max(done - filled - 1, 0)
    if filled:
        note = join(msg("빠진 날 {n}일치 보충", n=filled), note)
    if failed:
        note = join(note, msg("실패 {n}개", n=len(failed)))
    if later:
        note = join(note, msg("남은 {n}일치는 잠시 뒤 이어받습니다", n=len(later)))
    return CollectResult(rows=total, data_time=token or todo[-1], message=note, backlog=bool(later))


async def _collect_time(ctx: Context, product: GriddedProduct, time_value: str) -> tuple[int, list[str]]:
    """한 시각의 격자를 받아 저장하고 지점 값을 뽑습니다. (행 수, 레이어별 요약)을 돌려줍니다."""
    data_time = to_iso_utc(time_value)
    url = griddap_url(product.base, product.dataset, build_grid_query(product, time_value))
    rows = await fetch_rows(ctx.fetcher, url, timeout=GRID_TIMEOUT)
    grids = await asyncio.to_thread(rows_to_grids, product, rows, time_value)

    measurements: list[Measurement] = []
    summaries = []
    for grid in grids:
        stats = await asyncio.to_thread(ctx.store.save_grid, grid)
        summaries.append(msg("{layer} 유효 {pct}%", layer=grid.layer, pct=round(stats["coverage"] * 100)))
        spec = next(s for s in product.layers.values() if s.layer == grid.layer)
        for loc in OCEAN_LOCATIONS:
            value = sample_nearest(grid, loc.lat, loc.lon)
            if value is not None:
                measurements.append(
                    Measurement(
                        source=product.source, dataset=product.dataset, variable=spec.variable,
                        kind=product.kind, lat=loc.lat, lon=loc.lon, obs_time=data_time, value=value,
                        unit=spec.unit, location_id=loc.id,
                    )
                )
    saved = ctx.store.upsert_measurements(measurements)
    return sum(len(g.values) for g in grids) + saved, summaries


async def collect_oisst(ctx: Context) -> CollectResult:
    return await collect_product(ctx, OISST)


async def collect_smos(ctx: Context) -> CollectResult:
    return await collect_product(ctx, SMOS)


async def collect_smap(ctx: Context) -> CollectResult:
    return await collect_product(ctx, SMAP)


async def point_latest(fetcher: Fetcher, product: GriddedProduct, lat: float, lon: float) -> dict | None:
    """지점의 최신값. 격자가 결측이면 값은 None으로 돌아옵니다."""
    lat_c, lon_c = _clamp(lat, product.lat_range), _clamp(lon, product.lon_range)
    query = ",".join(
        f"{var}[(last)]{product.z}[({lat_c})][({lon_c})]" for var in product.layers
    )
    try:
        rows = await fetch_rows(fetcher, griddap_url(product.base, product.dataset, query))
    except NoData:
        return None
    if not rows:
        return None
    row = rows[0]
    result = {
        "time": to_iso_utc(row["time"]),
        "lat": row["latitude"],
        "lon": row["longitude"],
        "values": {},
    }
    for variable, spec in product.layers.items():
        value = finite(row.get(variable))
        result["values"][spec.layer] = value if value is None or spec.low <= value <= spec.high else None
    return result


async def point_series(
    fetcher: Fetcher, product: GriddedProduct, lat: float, lon: float, start_iso: str
) -> list[dict]:
    lat_c, lon_c = _clamp(lat, product.lat_range), _clamp(lon, product.lon_range)
    query = ",".join(
        f"{var}[({start_iso}):1:(last)]{product.z}[({lat_c})][({lon_c})]" for var in product.layers
    )
    try:
        rows = await fetch_rows(fetcher, griddap_url(product.base, product.dataset, query), timeout=120.0)
    except NoData:
        return []
    output = []
    for row in rows:
        entry = {"time": to_iso_utc(row["time"])}
        for variable, spec in product.layers.items():
            value = finite(row.get(variable))
            entry[spec.layer] = value if value is None or spec.low <= value <= spec.high else None
        output.append(entry)
    return output
