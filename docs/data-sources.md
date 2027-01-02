# 데이터 출처 상세

[English version](data-sources.en.md)

SUYA가 호출하는 모든 원격 서비스, 정확한 요청 형태, 받아 오는 변수, 적용하는 품질 규칙, 알려진 한계를 적었습니다.
서비스가 바뀌어 수집이 깨질 때 어디를 고쳐야 하는지 알 수 있도록 코드 위치도 함께 둡니다.

## 요약표

| ID | 코드 | 프로토콜 | 호스트 | 인증 | 기본 주기 |
|---|---|---|---|---|---|
| metar | `collectors/metar.py` | REST JSON | aviationweather.gov | 없음 | 5분 |
| openmeteo_current / forecast / marine, gfs_grid | `collectors/openmeteo.py` | REST JSON | api.open-meteo.com, marine-api.open-meteo.com, archive-api.open-meteo.com | 없음 (무료 10,000/일) | 15분 / 3시간 / 30분 / 3시간 |
| oisst, smos, smap, (mur) | `collectors/erddap.py` | ERDDAP griddap JSON | coastwatch.pfeg.noaa.gov, coastwatch.noaa.gov | 없음 | 6시간 확인 |
| hycom_grid, hycom_profiles | `collectors/hycom.py` | OPeNDAP ascii | ncss.hycom.org, tds.hycom.org | 없음 | 3시간 / 24시간 |
| argo | `collectors/argo.py` | ERDDAP tabledap CSV | erddap.ifremer.fr | 없음 | 1시간 |
| gosud | `collectors/gosud.py` | ERDDAP tabledap CSV | erddap.ifremer.fr | 없음 | 1시간 |
| osmc | `collectors/osmc.py` | ERDDAP tabledap CSV | osmc.noaa.gov | 없음 | 1시간 |
| (woa23) | `collectors/woa.py` | THREDDS NCSS CSV | www.ncei.noaa.gov | 없음 | 지점 조회 시 |
| windy | `collectors/windy.py` | REST JSON POST | api.windy.com | API 키 | 3시간 |

괄호는 주기 수집이 아니라 지점을 조회할 때만 호출하는 소스입니다.

## 공통 규칙

- 모든 요청은 `http.py`의 `Fetcher`를 거칩니다. 호스트별 동시 연결 2~4개, 연결 20초·응답 60~300초 제한, 500/502/503/504와 네트워크 오류는 2초·4초 간격으로 최대 3회 재시도, 429는 재시도하지 않고 `RateLimited`로 올려 1시간 이상 쉽니다.
- User-Agent는 `suya/<버전> (Antarctic ocean monitor; https://github.com/jongsu-king/SUYA)`입니다. 공용 서버 운영자가 트래픽 출처를 알 수 있게 합니다.
- 시각은 모두 UTC `YYYY-MM-DDTHH:MM:SSZ`로 통일해 저장합니다(`collectors/base.py: to_iso_utc`).
- 숫자는 `finite()`로 NaN·무한대를 걸러내고, 변수마다 물리 범위 밖은 버립니다.

## 1. METAR — NOAA Aviation Weather Center

- URL: `https://aviationweather.gov/api/data/metar?ids=NZSP,NZCM,NZFX,NZWD,NZPG,NZIR,SAWB,SCRM&format=json&hours=6`
  와 `…?bbox=-90,-180,-60,180&format=json&hours=6` 두 가지를 합칩니다. bbox만으로는 일부 기지가 빠지는 것을 확인했기 때문입니다.
- 받는 값: `temp`(°C), `dewp`(°C), `slp` 또는 `altim`(hPa), 관측 시각 `obsTime`(epoch), 위치, 기지 이름. `slp`가 `altim`과 20 hPa 넘게 다를 때, 100 hPa쯤 다르면 잘못 풀린 값으로 보고 `altim`을 쓰고, 그 밖에는(고도계 값 오타 등) 어느 쪽이 틀렸는지 알 수 없어 그 보고의 기압을 저장하지 않습니다.
- 저장: `source=metar`, `dataset=<ICAO>`, `location_id=metar:<ICAO>`, `quality=<기지 이름>`.
- 기지: NZSP 아문센-스콧(남극점), NZCM 맥머도 윌리엄스 필드, NZFX 피닉스 필드, NZWD 윌리엄스 필드, SAWB 마람비오(아르헨티나), SCRM 프레이(칠레). NZPG·NZIR는 운영이 끝났지만 목록에 두어 혹시 보고가 오면 받습니다.
- 한계: 기지마다 보고 간격이 다르고(30분~1시간), 남극점은 이슬점이 자주 비어 있습니다. 세종·장보고 기지는 METAR를 공개 네트워크에 보내지 않습니다.

## 2. Open-Meteo — GFS, 모델 예보, 해양, ERA5

### 2-1. 현재값 (`openmeteo_current`)
- URL: `https://api.open-meteo.com/v1/forecast?latitude=…&longitude=…&current=temperature_2m,apparent_temperature,dew_point_2m,wet_bulb_temperature_2m,surface_temperature,relative_humidity_2m,surface_pressure,wind_speed_10m&models=gfs_global&timezone=UTC`
- 24개 지점을 쉼표로 묶어 한 번에 요청합니다(호출 수 24로 계산됨).
- GFS 0.25°, 15분 간격으로 보간된 "현재" 값입니다. 관측이 아니라 모델입니다.

### 2-2. 모델별 예보 (`openmeteo_forecast`)
- `hourly=temperature_2m&models=gfs_global,ecmwf_ifs025,icon_global,gem_global,jma_gsm&forecast_days=7&past_days=1`
- 모델: NOAA GFS 0.25°, ECMWF IFS 0.25°, DWD ICON 0.125°, ECCC GEM 0.15°, JMA GSM 0.5°.
- `kind=forecast`로 저장되고 30일 지난 예보는 `prune()`이 지웁니다.

### 2-3. GFS 기온 격자 (`gfs_grid`)
- 2.5° 위도 × 10° 경도, 87.5°S~50°S(16 × 36 = 576점) + 남극점 1점. 100점씩 묶어 요청하고 묶음 사이에 5초 쉽니다.
- 일일 예산의 30%를 남겨 두고만 실행합니다(`consume_budget(reserve=0.3)`). 다른 수집이 예산 부족으로 멈추지 않게 하기 위해서입니다.

### 2-4. 해양 표층 수온 (`openmeteo_marine`)
- `https://marine-api.open-meteo.com/v1/marine?…&current=sea_surface_temperature`
- 응답의 `elevation`이 0보다 크면 **육지 격자**이므로 값을 버립니다. 실제로 해발 1023 m 격자에서 −1.8 °C가 내려왔습니다. "No data is available for this location" 오류도 결측으로 처리합니다.

### 2-5. ERA5 (지점 조회 시)
- `https://archive-api.open-meteo.com/v1/archive?…&daily=temperature_2m_mean,temperature_2m_min,temperature_2m_max`
- 최근 30일(종료일은 2일 전) 일별 기온. 재분석이라 1~5일 지연됩니다.

### 2-6. 예산
- 무료 한도는 하루 10,000 호출(지점 하나 = 1 호출)입니다. `MONITOR_OPENMETEO_DAILY_BUDGET`(기본 9,000)을 DB의 `kv` 표에서 날짜별로 세고, 넘으면 `BudgetExceeded`(RateLimited)로 1시간 이상 쉽니다. 예산이 풀리는 UTC 자정이 먼저 오면 그 1분 뒤에 다시 합니다. 지점 조회(기온 탭)는 3 호출, ERA5는 1 호출을 씁니다.
- 이용 조건: CC BY 4.0, 비상업적 무료. 결과물에 "Weather data by Open-Meteo.com" 표기가 필요합니다.

## 3. ERDDAP — OISST, SMOS, SMAP, MUR

### 공통
- 최신 시각을 먼저 묻습니다: `griddap/<dataset>.json?time[(last)]`. DB `kv`의 `token:<source>`와 같고 최근 7일 안에 빠진 날이 없으면 격자를 내려받지 않고 "원천 갱신 없음"으로 끝냅니다.
- 최신 시각이 토큰보다 새로우면 `time[(토큰):1:(최신)]`로 그사이에 나온 시각을 묻고, 빠진 날을 오래된 순으로 한 번에 3개, 최근 7개까지 받습니다. 나머지는 30초 뒤 이어받습니다. 토큰은 저장한 곳까지만 나아가므로 중간에 끊겨도 빈 날이 생기지 않고, 서버가 주지 못하는 날은 그 뒤 날을 받으면 건너뜁니다. 맨 처음 실행은 최신 하루만 받습니다.
- 원천이 앞선 날을 뒤의 날보다 늦게 올리기도 합니다. 그래서 확인할 때마다 최신 시각 앞 7일의 시각 목록을 묻고, 원천에는 있는데 `grids` 표에 없는 시각도 받습니다. 이렇게 늦게 받은 날은 토큰을 되돌리지 않고, 받지 못해도 실행은 실패로 치지 않습니다.
- 격자 요청: `var[(time)][(0.0)][(-89.875):2:(-40.125)][(-179.875):2:(179.875)]` — 위도·경도 stride 2로 0.5° 간격, 90°S~40°S. 응답 JSON 한 번에 약 1 MB.
- 격자는 `grids` 표에 gzip JSON으로 저장되고 `grid_stats()`가 60°S 이남 면적 가중 평균·최소·최대·유효 비율·2/98 백분위·해역별 평균을 함께 저장합니다.
- 해역 10곳의 값은 가장 가까운 격자에서 뽑아 `measurements`에도 넣습니다.

### 3-1. OISST v2.1 (`oisst`)
- 데이터셋 `ncdcOisst21NrtAgg_LonPM180` @ coastwatch.pfeg.noaa.gov. 변수 `sst`(°C), `anom`(°C, 1971–2000 OI SST V2 기후값 대비), `ice`(0~1), `err`.
- NRT(near-real-time) 집계라 보통 하루 1값, 1~2일 지연. 2주 이내 값은 잠정치입니다.
- 범위: sst −3~40, anom −15~15, ice 0~1.
- nullschool의 SST 레이어는 OISST, OSTIA, RTGSST 세 가지를 번갈아 쓰는데 그중 OISST가 ERDDAP으로 공개됩니다.

### 3-2. SMOS (`smos`) / SMAP (`smap`)
- `noaacwSMOSsss3day`(3일 합성), `noaacwSMAPsssDaily`(일별) @ coastwatch.noaa.gov. 변수 `sss`(PSU).
- **28~37 PSU 밖은 버립니다.** SMAP 응답에서 0.00과 42.83이 확인되었습니다. 저온(< 5 °C)에서 L-밴드 민감도가 떨어져 오차가 크고, 해빙·연안 40~100 km는 결측입니다. 실측 기준으로 조사한 유효 비율은 60~65°S에서 20~35%, 65°S 이남 0~11%였습니다.
- 그래서 염분 **지도**는 HYCOM을, 염분 **실측**은 Argo를 기준으로 보라고 안내합니다.

### 3-3. MUR SST (지점 조회 시)
- `jplMURSST41` @ coastwatch.pfeg.noaa.gov. 변수 `analysed_sst`, `analysis_error`, `sea_ice_fraction`. 0.01° 해상도, 하루 1값.
- 서버가 종종 503을 돌려주므로 지점 조회 결과에 "응답 없음: MUR"로 표시될 수 있습니다.

## 4. HYCOM ESPC-D-V02 — 미 해군 전구 해양 예측

- 데이터셋: `FMRC_ESPC-D-V02_t3z_best.ncd`(수온 `water_temp`, °C), `FMRC_ESPC-D-V02_s3z_best.ncd`(염분 `salinity`, PSU). 1/12°(0.08° 경도, 0.04° 위도), 40개 층(0~5000 m), 3시간 간격, 분석 + 8일 예보.
- 접근: OPeNDAP `.ascii` 부분 요청. 예: `…_best.ncd.ascii?salinity[60][0][0:12:1000][0:6:4499]` = 시각 인덱스 60, 수심 0 m, 위도 80°S~40°S를 12칸(0.48°)마다, 경도 전체를 6칸(0.48°)마다.
- 시각 축은 `hours since <분석 기준 시각>`이며 `.das`에서 기준을 읽고 현재 시각에 가장 가까운 인덱스를 고릅니다. 같은 시각이면 다시 받지 않습니다(`token:hycom_salt_0` 등).
- 호스트: `ncss.hycom.org`를 먼저, 실패하면 `tds.hycom.org`. tds는 일부 요청(위도 범위가 작은 요청, `time` 전체 요청)에 500을 돌려주는 것을 확인했습니다. 격자 하나에 3~30초 걸립니다.
- 지도용 격자 12개(2변수 × 6수심)는 병렬로 받고, 일부가 실패해도 성공한 것은 저장합니다.
- 지점 프로파일(`fetch_profile`): `[time][0:1:39][lat][lon]` 한 열을 받습니다. 두 변수를 병렬로 요청해도 30~60초 걸립니다. 격자상 육지(NaN)면 "모델 격자상 육지이거나 빙붕입니다".
- 범위: 수온 −3~40, 염분 20~42. 80°S 이남은 모델에 없습니다.
- 라이선스: 공개. HYCOM 컨소시엄과 미 해군연구소(NRL) 출처 표기.

## 5. Argo — 플로트 프로파일

- 데이터셋 `ArgoFloats` @ erddap.ifremer.fr (tabledap, CSV).
- 목록: `platform_number,cycle_number,direction,time,latitude,longitude,data_mode,position_qc,pres,pres_qc,pres_adjusted,pres_adjusted_qc,temp,temp_qc,psal,psal_qc,temp_adjusted,…&latitude<=-55&time>=now-30days&pres<=100&orderByMin("platform_number,cycle_number,direction,pres")` — 사이클과 관측 방향마다 100 dbar 안에서 압력이 가장 낮은 행 하나. 같은 사이클에 상승·하강이 다 있으면 상승 쪽을 씁니다. 조사 당시 30일에 600여 개.
- 층별 값: `…&platform_number="<id>"&cycle_number=<n>` 으로 프로파일 하나씩. 한 번에 120개(최신순)를 받고 남아 있으면 30초 뒤 다시 돌아 밀린 것을 처리합니다(`backlog`).
- **품질 규칙** (`argo.select_value`):
  - `data_mode`가 A(실시간 보정) 또는 D(지연 보정)면 `*_adjusted` 값과 `*_adjusted_qc`를, R이면 원시값과 `*_qc`를 봅니다.
  - QC 플래그 `1`(good), `2`(probably good)만 받습니다. `3`(probably bad), `4`(bad), `8`(estimated), `9`(missing) 등은 버립니다.
  - `direction=A`(상승) 관측이 있으면 하강(D) 관측은 버립니다.
  - 수온 −3~40 °C, 염분 20~42 PSU, 압력 0~12000 dbar 밖은 버립니다.
  - 실제 사례: 플로트 1902223 cycle 282는 `psal=0.014, psal_qc=4` 였습니다. 플래그를 안 보면 염분 0이 그래프에 찍힙니다.
- **표층 값** (`seawater.surface_values`): 프로파일의 표층 수온·염분은 받아 둔 층별 값 가운데 100 dbar 안에서 그 값이 있는 가장 얕은 층입니다. 수온과 염분을 따로 고르고, 측정 행의 `depth_m`에 그 층의 수심을 적습니다. 100 dbar 안에 쓸 값이 없으면 표층 행을 두지 않습니다. 목록의 값은 층별 값을 받기 전까지만 쓰는 임시값이고, 목록 행의 압력 플래그가 나쁘면 쓰지 않습니다.
  - 이전 버전은 목록의 첫 행을 그대로 표층 값으로 적었습니다. 올린 뒤 첫 수집 때 한 번, 층별 값이 있는 프로파일의 표층 행을 다시 고릅니다(`kv`의 `argo:surface`). 실제 DB 사본에서 확인한 사례(2026-11-11): 플로트 6903128 cycle 178의 표층 염분 27.581 → 33.995(5.5 m).
- 압력(dbar)은 Saunders & Fofonoff(1976)로 수심(m)으로 바꿉니다.
- `position_qc=8`은 해빙 아래에서 위치를 추정한 프로파일입니다. 화면에 "추정 위치"로 표시합니다.
- 지연 보정(D)이 나중에 나오면 `data_mode`가 바뀐 것을 감지해 층별 값을 다시 받습니다.
- 출처 표기 의무: "These data were collected and made freely available by the International Argo Program and the national programs that contribute to it." (doi:10.17882/42182)

## 6. GOSUD — 항해 중 선박 관측

- 데이터셋 `gosud` @ erddap.ifremer.fr. 변수 `SSTP`(표층 수온), `SSPS`(표층 염분)와 각 `_QC`, `ship_call_sign`.
- 요청: `latitude<=-50&time>=now-30days&orderByLimit("ship_call_sign,time/1hour,1")` — 선박별 1시간에 1점.
- QC 1·2만. 실제 사례: 59°S에서 26 °C(플래그 4).
- 79°S 이북 값만 남깁니다(OSMC와 같은 한계). 실제 사례: 8°S 부근을 지나던 선박 VRLJ4의 24 °C가 위도 −80.1°, 플래그 1로 들어옴(2026-12-10).
- 수온이 저장된 최신 OISST 격자와 10 °C 넘게 다른 보고는 염분까지 버립니다(OSMC와 같은 규칙). 격자가 없거나 그 자리에 분석값이 없으면(해빙, 연안) 판단하지 않습니다. 실제 사례: 선박 WLZ9WHS의 18.6 °C가 53.1°S, 플래그 1로 들어옴(2026-12-04, OISST 7.6 °C).
- 염분을 보내는 선박은 일부(열염 센서 장착 선박)뿐입니다.

## 7. OSMC — GTS로 들어온 실시간 현장 관측

- 데이터셋 `OSMC_30day` @ osmc.noaa.gov (tabledap, CSV). NOAA OSMC(Observing System Monitoring Center)가 세계기상통신망(GTS)으로 들어온 현장 보고를 최근 30일치 모아 둔 표입니다. 메타데이터의 라이선스는 CC0 1.0입니다.
- 받는 플랫폼: 표류 부이, 해빙 부이, 선박, 무인 수상정, 계측 동물(센서를 단 물범 등). `PROFILING FLOATS AND GLIDERS`는 Argo(5절)와 겹치므로 요청에서 빼고, 서버 조건에 걸리지 않는 `PROFILING FLOATS AND GLIDERS (GENERIC)`는 받은 뒤 버립니다. 종류가 `UNKNOWN`처럼 다르게 적혀 온 Argo 플로트도 있어서, Argo 수집이 이미 프로파일을 저장한 플랫폼 번호의 보고는 종류와 무관하게 버립니다. 멈춘 표류 부이 검사도 `DRIFTING BUOYS (GENERIC)`를 같은 종류로 봅니다.
- 받는 값: 표층 `sst`(°C)·`sss`(PSU), 수심별 `observation_depth`(m)·`ztmp`·`zsal`, 기상 `atmp`·`dewpoint`(°C)·`slp`(hPa).
- 요청: 공통 조건 `latitude<=-50&time>=now-<N>days&platform_type!="PROFILING FLOATS AND GLIDERS"`에 아래 넷을 차례로 붙여 보냅니다. 한 번 수집에 약 50초 걸립니다.

  | 받는 열 | 값 조건 | 솎기 |
  |---|---|---|
  | `observation_depth,ztmp,zsal` | `ztmp>=-1000` | `orderByLimit("platform_code,observation_depth,time/1hour,1")` |
  | `sst` | `sst>=-1000` | `orderByLimit("platform_code,time/1hour,1")` |
  | `sss` | `sss>=-1000` | 같음 |
  | `atmp,dewpoint,slp` | `slp>=-1000` | 같음 |

  - 플랫폼마다(수심별 값은 수심마다) 1시간에 1점으로 줄입니다.
  - 빈 값(NaN)을 `!=NaN`으로 거르면 서버가 500을 돌려줍니다. 그래서 값의 아래 한계를 조건으로 씁니다. 한계는 어떤 값보다도 낮은 −1000입니다. 한계가 물리 범위에 가까우면 깨진 보고의 범위 밖 값이 서버에서 걸러져, 우연히 범위에 든 값만 도착합니다(표류 부이 4784508의 2026-12-25 00:00 UTC 보고는 수온 −161.37 °C와 해면 기압 922.2 hPa였고, `sst>=-5`일 때는 기압만 도착해 저장됐습니다). 빈 값을 거르는 방식이라 수온 없이 염분만 있는 수심 보고와 기압 없이 기온만 있는 기상 보고는 받지 못합니다.
  - 서버가 데이터셋을 잠시 찾지 못해 내는 404는 "관측 없음"이 아니라 실패로 기록합니다. "Your query produced no matching results"일 때만 빈 결과로 봅니다.
- 기간: 하루에 한 번은 30일 전체를, 그 사이에는 최근 3일만 받습니다(`kv`의 `osmc:last_full`). 늦게 들어온 보고는 다음 전체 수집 때 채워집니다.
- **품질 규칙** (`osmc.read_reports`, `osmc.stuck_hours`, `osmc.build_rows`): 이 데이터셋에는 QC 플래그가 없습니다. 그래서 범위와 위치로만 거릅니다.
  - 수온 −3~40 °C, 염분 20~42 PSU, 수심 0~12000 m, 기온·이슬점 −95~30 °C, 해면 기압 890~1070 hPa 밖은 버립니다. 이슬점이 기온보다 높으면 둘 다 버립니다.
  - 한 플랫폼이 한 시각에 보낸 값 가운데 이 범위 밖인 것이 범위 안인 것보다 많거나 같으면 그 보고를 통째로 버립니다. 그런 보고에서 범위에 든 값은 우연히 든 것입니다. 실제 사례: 표류 부이 3269853이 2026-12-21 00:00 UTC 보고로 수온 −272~54 °C, 염분 최대 164, 수심 최대 11,521 m를 보냈고 수심 2,918 m의 38.6 °C가 범위 검사를 통과함. 같은 시각의 표류 부이 6406525는 기온 −83.61 °C와 해면 기압 1562.2 hPa, 두 값만 보냄.
  - 해수 값은 79°S 이북 것만 남깁니다. 그보다 남쪽은 빙붕이나 대륙 위입니다. 기상 값에는 이 제한이 없지만, 선박이 79°S 이남에서 보낸 것으로 들어온 보고는 기상 값도 버립니다. 실제 사례: 선박 VRLJ4의 기온 29.0 °C가 위도 −80.1°로(2026-12-10), 9V3785의 23.5 °C가 −81.0°로(2026-12-01) 들어옴.
  - 바다에서 300 km 넘게 떨어진 선박 보고는 통째로 버립니다(`osmc.inland`). 바다인지는 저장된 최신 HYCOM 표층 수온 격자(`hycom_temp_0`)로 보고, 격자가 아직 없으면 판단하지 않습니다. 실제 사례: 8.0°S를 지나던 선박 9HJF9의 2026-12-31 15:00 UTC 보고가 위도 −71.0°로 들어와 기온 26.8 °C가 저장됨. 바다에서 494 km 떨어진 자리이고, 다른 선박 위치 15,042개는 모두 167 km 안이었습니다.
  - 수집 시각보다 6시간 넘게 앞선 시각의 보고는 시계가 틀린 것으로 보고 버립니다.
  - **멈춘 표류 부이**: 시간별 보고가 12회 연속 위도·경도 0.002° 안에 있으면 좌초했거나 회수된 부이로 보고, 그 시간대의 해수 값을 버립니다. 이미 저장된 그 시간대의 해수 값도 지웁니다(`Store.delete_measurements`). 기상 값은 남깁니다. 정박한 선박은 멈춰 있는 것이 정상이라 표류 부이에만 적용합니다.
  - 실제 사례(2026-11-11): 표류 부이 2802071은 712시간 동안 제자리였습니다. 해수 값은 한 행도 저장하지 않았고, 해면 기압은 주변 부이와 1 hPa 안에서 맞아 남겼습니다. 플랫폼 1897495는 88.0°S에서 수심 29.2 m에 수온 44.38 °C·염분 76.84, 수심 1725 m에 수온 12.34 °C를 보냈고 범위와 위치 규칙에 모두 걸렸습니다. 선박 2KZJ7DD의 해면 기압 868.9 hPa는 범위 밖이라 버렸습니다.
- 저장: `source=osmc`, `dataset=<platform_code>`, `quality=<platform_type>`, `kind=observation`. 표층 값은 `level=surface`, 수심별 값은 `level=depth:<m>`과 `depth_m`(수심 0은 `surface`), 기상 값은 `level=2m`입니다. `2m`는 다른 기상 자료와 맞춘 표기이고 실제 센서 높이가 아닙니다(부이는 수면 가까이, 선박은 더 높이 있습니다).
- 쓰임: 엑셀 `OSMC관측` 시트와 `이온조성` 시트에 들어갑니다. 지점 조회에서는 300 km 안, 최근 30일, 수심 10 m까지의 가장 가까운 수온·염분을 한 줄씩 보여 줍니다. 대표값과 `월간요약`에는 쓰지 않습니다.
- 실제 수집(2026-11-11, 30일 전체): 플랫폼 71개 46,096행. 표류 부이 40개 37,165행, 선박 20개 4,770행, 해빙 부이 3개 2,144행, 무인 수상정 1개 1,511행, 계측 동물 7개 506행. 항목별로는 표층 수온 27,031행, 해면 기압 15,287행, 기온 1,693행, 이슬점 1,172행, 표층 염분 407행(무인 수상정 한 대), 수심별 수온·염분 253행씩(계측 동물)입니다.
- 한계: 품질 검사를 거치지 않은 값이라 한두 번 튀는 값은 그대로 남습니다. 확인한 사례: 표류 부이 7810718이 61.7°S에서 단 한 번 보낸 13.57 °C, 해빙 부이 4804098의 첫 보고 9.54 °C(다음 보고는 −1.24 °C). 앞뒤 값과 비교하는 검사는 이 자료에서 한 건도 잡지 못해 넣지 않았습니다. 표층 염분을 보내는 플랫폼은 조사 당시 무인 수상정 한 대뿐이었습니다.

## 8. World Ocean Atlas 2023 (지점 조회 시)

- URL: `https://www.ncei.noaa.gov/thredds-ocean/ncss/grid/woa23/DATA/<temperature|salinity>/netcdf/decav/0.25/woa23_decav_<t|s><MM>_04.nc?var=<t|s>_an&latitude=…&longitude=…&accept=csv`
- `decav` = 1955–2022 전 기간 평균, 0.25°. 월별 파일(`01`~`12`)은 1500 m까지, 연평균 파일(`00`)은 5500 m까지라 깊은 층은 연평균으로 채웁니다.
- `_an` = 객관 분석값. 격자상 육지면 NaN.

## 9. Windy Point Forecast API (선택)

- `POST https://api.windy.com/api/point-forecast/v2` JSON `{lat, lon, model, parameters:[temp,dewpoint,rh,pressure], levels:[surface,1000h,…,150h], key}`.
- 응답 `ts`(ms epoch), `units`, `temp-surface`, `temp-850h` … 켈빈과 파스칼을 °C·hPa로 바꿉니다.
- **testing(무료) 키**: 하루 500회, "randomly shuffled and slightly modified data"를 돌려줍니다(Windy 가격 페이지). 그래서 `quality=windy_testing_shuffled`로 저장하고 그래프에 "(변형값)"이라고 적습니다. professional 키는 하루 10,000회.
- 이 API에는 수온·염분 항목이 없습니다(Windy 커뮤니티 답변과 문서로 확인). 모델은 GFS, ICON, AROME 등이며 ECMWF는 라이선스상 제외됩니다.
- 웹사이트(windy.com)의 내부 엔드포인트는 쓰지 않습니다. 일반 이용약관 4.6.1이 자동화된 수집·크롤링을 금지합니다.

## 10. 쓰지 않는 것과 이유

| 후보 | 이유 |
|---|---|
| nullschool 내부 데이터 파일 | 공개 API 없음. About 페이지는 라이선스를 inquiries@nullschool.net 문의로 안내. 원천(GFS·OISST)을 직접 받음 |
| Windy 웹사이트 내부 주소 | 이용약관 금지 |
| Copernicus Marine (GLORYS12, ARMOR3D, OSTIA) | 계정 로그인 필요. 계정이 있으면 `collectors/`에 어댑터를 추가할 수 있음 |
| MEOP 해양 포유류 CTD | 해빙 아래 염분에 가장 좋은 실측이지만 품질 검사를 마친 자료는 실시간 API 없이 파일로만 배포. GTS로 들어온 실시간 값은 OSMC(7절)로 받음 |
| NSIDC 해빙 농도 | OISST의 `ice`와 MUR의 `sea_ice_fraction`으로 대체 |
| IEM(Iowa Environmental Mesonet) METAR 아카이브 | AWC가 최근 자료를 바로 주므로 불필요. 과거 자료가 필요하면 후보 |

## 11. 수집한 값이 저장되는 표

| 표 | 내용 | 키 |
|---|---|---|
| `measurements` | 지점값. source, dataset, variable, kind(observation/satellite/analysis/model/forecast/climatology), lat, lon, level, depth_m, pressure_hpa, obs_time, value, unit, location_id, quality | (source, dataset, variable, lat, lon, level, obs_time) |
| `grids` | 지도 레이어 스냅샷(gzip JSON)과 통계 | (layer, valid_time) |
| `argo_profiles` | 프로파일 목록과 층별 값 JSON | (platform, cycle) |
| `seawater_ions` | 염분 행마다 환산한 기준 염분과 주요 이온 여덟 가지 g/kg, 범위 검사 결과 `salinity_check` (12절). 트리거가 `measurements`와 맞춥니다 | (source, dataset, lat, lon, level, obs_time) |
| `seawater_ions_mmol` (뷰) | 같은 행의 mmol/kg | |
| `argo_level_ions` (뷰) | Argo 층마다 수온·염분, 환산 이온 g/kg, 범위 검사 결과. 저장 공간을 쓰지 않습니다 | |
| `grid_ions` (뷰) | 염분 격자마다 60°S 이남 평균과 해역 평균에서 환산한 기준 염분, 이온 g/kg·mmol/kg, 범위 검사 결과. 저장 공간을 쓰지 않습니다 | |
| `runs` / `source_state` | 수집 기록, 다음 실행 시각, 연속 오류 수 | |
| `kv` | 원천 갱신 토큰, 일일 예산, 엑셀 생성 기준 | |

변수 이름: `sea_water_temperature`, `sea_water_salinity`, `sst_anomaly`, `sea_ice_fraction`, `sst_uncertainty`, `air_temperature`, `apparent_temperature`, `dew_point`, `wet_bulb_temperature`, `surface_temperature`, `relative_humidity`, `surface_pressure`, `sea_level_pressure`, `wind_speed`.

## 12. 염분에서 환산하는 이온 조성

원격 서비스에서 받는 값이 아니라 SUYA가 저장된 염분에서 계산하는 값입니다(`composition.py`).
바닷물에 녹은 주요 이온의 비율은 어느 바다에서나 거의 같다는 성질을 써서, 실용 염분 S_P 하나에서 이온별 양을 환산합니다.

- 기준 염분: S_R = (35.16504 / 35) × S_P [g/kg]
- 이온 i의 양: S_R × (기준 조성에서 i의 질량 분율) [g/kg], 몰질량으로 나누면 [mmol/kg]. kg은 바닷물 1 kg입니다.
- 염소량: S_P / 1.80655 [g/kg]. 이온 세기는 물 1 kg 기준 [mol/kg]으로 화면과 `suya ions`에만 보입니다.
- 질량 분율과 몰질량: Millero, Feistel, Wright, McDougall (2008), "The composition of Standard Seawater and the definition of the Reference-Composition Salinity Scale", Deep-Sea Research I 55, 50–72 (doi:10.1016/j.dsr.2007.10.001).

DB와 엑셀에 쌓는 성분은 여덟 가지이고 녹은 염 질량의 99.85 %입니다. 나머지 일곱 가지(B(OH)₃, CO₃²⁻, Sr²⁺, B(OH)₄⁻, F⁻, OH⁻, CO₂)는 화면의 `이온 조성` 탭, 엑셀 `이온환산계수` 시트, `suya ions`에서 봅니다.

| 성분 | 기호 | DB 열 | 질량 비율 % | 염분 35에서 g/kg | 염분 35에서 mmol/kg |
|---|---|---|---|---|---|
| 염화 이온 | Cl⁻ | `chloride_g_kg` | 55.0340 | 19.3527 | 545.870 |
| 나트륨 이온 | Na⁺ | `sodium_g_kg` | 30.6596 | 10.7815 | 468.967 |
| 황산 이온 | SO₄²⁻ | `sulfate_g_kg` | 7.7132 | 2.7123 | 28.235 |
| 마그네슘 이온 | Mg²⁺ | `magnesium_g_kg` | 3.6506 | 1.2837 | 52.817 |
| 칼슘 이온 | Ca²⁺ | `calcium_g_kg` | 1.1719 | 0.4121 | 10.282 |
| 칼륨 이온 | K⁺ | `potassium_g_kg` | 1.1350 | 0.3991 | 10.208 |
| 탄산수소 이온 | HCO₃⁻ | `bicarbonate_g_kg` | 0.2980 | 0.1048 | 1.718 |
| 브롬화 이온 | Br⁻ | `bromide_g_kg` | 0.1913 | 0.0673 | 0.842 |

**한계.** 이 값은 측정값이 아니라 환산값입니다.

- 실제 바닷물의 조성은 기준 조성과 조금 다릅니다. 위성·모델 염분의 오차는 이온 값에도 같은 비율로 들어갑니다.
- 해빙이 얼거나 녹는 곳의 브라인, 강물·빙하 융해수가 섞이는 곳에서는 이온 비율 자체가 달라질 수 있는데, 이 환산은 그것을 반영하지 않습니다.
- 탄산·붕산 계열(HCO₃⁻, CO₃²⁻, B(OH)₃, B(OH)₄⁻, CO₂, OH⁻)은 표준 조건의 기준 조성 값이며 수온과 pH에 따른 실제 화학종 분포를 따르지 않습니다.
- 염분이 없거나 0 이하인 행은 환산하지 않습니다.

저장: 염분 행이 `measurements`에 들어오거나 바뀌거나 지워질 때마다 트리거가 `seawater_ions`의 같은 키 행을 맞춥니다. 프로그램을 처음 올린 뒤 한 번, 이미 있던 염분 행을 모두 채웁니다(`kv`의 `ions:method`로 한 번만).
Argo 층별 염분은 `argo_profiles`에 한 번만 저장하고, 이온 값은 `argo_level_ions` 뷰가 읽을 때 계산합니다. 같은 수십만 행을 표로 한 번 더 두지 않기 위해서입니다.

### 염분 범위 검사

저장된 염분이 그 수심에서 나올 수 있는 범위 안에 있는지 보고 표시합니다(`ranges.py`). **값을 지우거나 고치지 않습니다.**

- 범위: Boyer, T. and S. Levitus (1994), *Quality Control and Processing of Historical Oceanographic Temperature, Salinity, and Oxygen Data*, NOAA Technical Report NESDIS 81, 부록 A의 표 3f(Southern Ocean). 표준 수심 33개(0~5500 m)마다 하한과 상한이 있습니다. <https://repository.library.noaa.gov/view/noaa/13443/noaa_13443_DS1.pdf>
- 적용 구간: 같은 보고서의 규칙대로, 표준 수심의 범위를 위로는 앞 표준 수심까지 거리의 3/4, 아래로는 다음 표준 수심까지 거리의 1/4까지 씁니다. 예: 100 m 범위(30.5~36.5)는 81.25 m 초과 106.25 m 이하에 적용합니다. 수심을 모르는 행은 표층(0 m) 범위를 씁니다.
- 결과: `seawater_ions.salinity_check`와 `argo_level_ions.salinity_check`에 `ok`, `low`, `high`. 엑셀의 `범위 검사` 열에는 벗어난 행만 `낮음`·`높음`으로 적고, 쓴 범위 표는 `염분범위` 시트에 있습니다. `kv`의 `ions:check`에 범위 표의 판(`boyer1994-so/1`)을 적어 두고, 표가 바뀌면 모든 행을 한 번 다시 판정합니다.
- 한계: 보고서가 밝힌 대로 범위는 일부러 넓습니다. 그래서 큰 오류만 걸립니다. 2.5 m까지의 구간은 0~40이라 표층 값은 사실상 걸리지 않고, 범위 안에 있다고 그 값이 맞다는 뜻도 아닙니다. 남극해 표는 위도와 상관없이 저장된 모든 염분에 씁니다(보고서에서 남극해 구역의 경계는 확인하지 못했습니다).
- 실제 DB 사본에서 확인(2026-11-11): 지점값 4,007행은 모두 `ok`였습니다. `argo_level_ions` 525,907행 가운데 1,647행이 `high`(플로트 7900928의 325~1,246 m 1,597개, 플로트 7901081의 345~511 m 50개)였고 `low`는 없었습니다.

### 부피 기준 (mmol/L)

mmol/kg에 바닷물 밀도를 곱해 mmol/L로 바꿉니다: mmol/L = mmol/kg × ρ / 1000.

- 밀도 ρ: 그 행의 염분과 수온에서의 1기압 밀도(Millero & Poisson 1981, `seawater.density_surface`). 염분 35, 5 °C에서 1027.675 kg/m³입니다.
- 수온: 같은 자료·데이터셋·위치·층·시각의 수온 행. 짝이 되는 수온이 없는 염분 행은 밀도와 mmol/L 칸을 비웁니다. 수온 −3~40 °C, 염분 42 이하에서만 계산합니다.
- 현장 압력은 넣지 않았습니다. 깊은 층의 실제 밀도는 이보다 큽니다(1000 m에서 약 0.4 %).
- DB에는 저장하지 않습니다. 엑셀 `이온조성` 시트, `suya export ions`, `suya ions --temperature`가 읽을 때 계산합니다. Argo 층별 파일과 `argo_level_ions`에는 넣지 않았습니다.
- 실제 DB 사본에서 확인(2026-11-11): 지점값 4,007행 가운데 4,000행에 짝이 되는 수온이 있었습니다.

### 전범위 격자의 이온 환산

지점값뿐 아니라 지도에 쓰는 염분 격자(`hycom_salt_<수심>`, `smos_sss`, `smap_sss`)도 같은 계수로 환산합니다. 환산이 염분에 비례하므로, 평균 염분을 환산한 값은 칸마다 환산한 뒤 같은 가중치로 평균한 값과 같습니다.

- 해역 평균: `grid_ions` 뷰가 격자 시각마다 60°S 이남 전체(`area` = `all`)와 해역 5곳(`weddell`, `indian`, `west_pacific`, `ross`, `amundsen_bell`)의 평균 염분에서 기준 염분, 주요 이온 여덟 가지의 g/kg·mmol/kg, 범위 검사 결과를 냅니다. 평균이 없는 해역은 행이 없습니다. 엑셀 `격자이온` 시트가 그 달의 행을 옮깁니다.
- 칸별 값: `suya export grid-ions --layer <레이어> --out <파일>`과 메뉴 `파일 > CSV 내보내기 > 현재 레이어 이온…`이 그 레이어의 최신 격자에서 값이 있는 칸마다 한 행을 씁니다. 열은 `valid_time`, `lat`, `lon`, `depth_m`, `practical_salinity`, `reference_salinity`, 이온 여덟 가지의 `_g_kg`와 `_mmol_kg`, `salinity_check`입니다. 반올림하지 않은 값이고, 60°S 이북의 칸도 들어갑니다(해역 평균은 60°S 이남만 봅니다). 염분 레이어가 아니거나 아직 수집되지 않은 레이어는 거절합니다.
- 지도: 염분 레이어에서 `표시` 상자로 이온과 단위(g/kg, mmol/kg)를 고르면 범례 눈금, 커서 값, 설명줄이 그 이온의 농도로 바뀝니다. 색과 무늬는 염분 지도와 같습니다.
- 저장: 칸별·해역별 이온 값은 DB에 저장하지 않습니다. 읽을 때마다 `grids`의 격자와 통계에서 계산합니다. 격자 한 장이 수만 칸이라, 저장하면 같은 정보를 여러 배로 두게 되기 때문입니다.
- 한계: 해역 평균 염분은 통계에 소수 셋째 자리까지 저장되어 있어 0.0005 PSU까지의 반올림 오차가 이온 값에도 들어갑니다. 짝이 되는 수온을 쓰지 않으므로 mmol/L은 없습니다. 범위 검사는 레이어의 수심(위성 염분은 0 m)으로 보며, 표층 범위가 0~40이라 위성 염분과 0 m 층은 사실상 걸리지 않습니다. 이온을 잰 지도가 아니라 염분 지도를 다른 눈금으로 읽은 것이므로 위의 한계가 그대로 적용됩니다.
- 실제 DB 사본에서 확인(2026-11-11): `grid_ions` 1,493행(2026-11 시트에 1,481행)에 범위 표시는 없었습니다. 칸별 CSV는 `hycom_salt_0` 49,949행, `hycom_salt_2000` 42,597행, `smos_sss` 29,624행, `smap_sss` 22,565행이었고, 모든 행이 격자 값에 계수를 곱한 값과 일치했습니다.
