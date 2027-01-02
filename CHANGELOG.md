# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- **A server error keeps the reason the server gave.** After retrying an HTTP 500, 502, 503 or
  504 answer, the failure only said `HTTP 500`. Since 2026-12-05 the OSMC server has answered
  every request with a proxy error page, and the log showed `osmc.noaa.gov: HTTP 500` for days
  without telling a broken proxy from a bad query. The failure now ends with the short reason,
  such as `osmc.noaa.gov: HTTP 500: Proxy Error`. An HTML error page gives only its title.
- **A run skipped for the Open-Meteo call budget is tried again when the budget resets.** The
  budget resets at 00:00 UTC, but a skipped run waited its whole interval. One installation
  skipped the temperature map at 22:11 UTC and tried again at 01:11 UTC, 71 minutes after the
  budget was free again, with a map that was nine hours old by then. The next try now comes one
  minute after 00:00 UTC when that is sooner than the interval. The budget and its reserve are
  unchanged.
- **The daily clean-up removes call budget counters older than 30 days.** Every day left one
  `openmeteo_budget:<date>` row (and one `windy_budget:<date>` row with a Windy key) in the `kv`
  table for good. The counters of the last 30 days stay for looking back at the usage.
- **The log says when a source collects again after any failure.** `monitor.log` recorded the
  recovery only for a source that had not reached its server. After failures the server answered,
  such as the HTTP 503 and the "unknown datasetID" 404 an ERDDAP server gives while it reloads, the
  warnings stopped without a line saying that collection was working again. The first successful
  run after such failures now writes the same line.

### Fixed

- **An OSMC ship report placed deep inside the continent is dropped.** The ship 9HJF9 was passing
  8.0°S when its report for 2026-12-31 15:00 UTC came in at 71.0°S, and 26.8 °C was stored as the air
  temperature of a spot 494 km from the sea. A ship report more than 300 km from the nearest sea cell
  of the stored HYCOM surface grid is now dropped whole. The other 15,042 ship positions checked were
  all within 167 km. Rows already stored are not removed.
- **A failed Excel save names its cause in plain words and in the chosen language.** On 2026-12-30 at
  09:47 UTC the disk filled up during a save and the source table showed `FetchError: OSError:
  [Errno 28] No space left on device`. It now says that the Excel files could not be saved because the
  disk is full. The messages for too little free space and for a workbook that is open no longer start
  with `FetchError: OSError:` or `FetchError: PermissionError:`, and they follow a later change of the
  display language.
- **A call limit notice written in HTML is shown as plain text.** On 2026-12-29 at 11:50 UTC the
  Ifremer server answered GOSUD with an HTTP 429 and a French notice, and the source table showed it
  as `a &eacute;t&eacute; temporairement limit&eacute;.<br/><br/>Cette limitation`. Tags inside an
  error message are now removed and character references are read before the message is shortened, so
  more of the text fits too.
- **An Argo run that stored new profiles but no levels no longer reads as if nothing arrived.** On
  2026-12-28 at 23:28 UTC the list arrived and 40 new profiles were stored with their surface
  values, then every request for levels got an HTTP 503. The run said `Could not fetch Argo
  profiles` and the source table kept the data time of the day before, 2026-12-27 15:49 UTC,
  instead of 2026-12-28 19:20 UTC. Such a run is still an error and is retried as before, but its
  message now says that the list was stored and the data time is that of the newest listed profile.
- **An Argo float that OSMC lists under another platform type is no longer stored twice.** The
  request leaves out `PROFILING FLOATS AND GLIDERS` because the Argo source covers them, but OSMC
  sends some floats as `UNKNOWN`. The float 7902160 had 998 depth values stored from OSMC for
  2026-12-18 11:31 UTC, the time of the profile the Argo source had stored. A report whose
  platform number already has profiles stored by the Argo source is now dropped. In a 30-day
  collection that was 4,391 of 72,610 lines, from five floats. A float the Argo source has not
  stored is kept. Rows already stored are not removed.
- **A garbled OSMC report is recognised when its impossible values are below the old request
  limits.** The requests asked the server only for water at −5 °C or more, salinity at 0 or more
  and pressure at 800 hPa or more, so the server removed such values before the check for garbled
  reports could count them. The drifting buoy 4784508 reported water at −161.37 °C and a pressure
  of 922.2 hPa for 2026-12-25 00:00 UTC; only the pressure arrived and it was stored. The requests
  now use −1000 as the limit, which only leaves out missing values, and the impossible values are
  still dropped after download. A 30-day collection receives about 420 more lines out of 74,000.
  Rows already stored are not removed.
- **A GOSUD report placed in the wrong sea is dropped.** The check that drops an OSMC report whose
  water is far from the OISST analysis did not cover GOSUD, where the same ships report. The ship
  WLZ9WHS came in at 53.1°S with 18.6 °C and a good flag, beside an analysis of 7.6 °C, and the
  value was stored. A GOSUD report whose water differs from the latest stored OISST grid by more
  than 10 °C is now dropped with its salinity. In 30 days of stored GOSUD water no other value
  differed by more than 7 °C. Where the grid has no value nothing is checked. Rows already stored
  are not removed.
- **An OSMC report placed in the wrong sea is dropped.** The drifting buoy 1401839 floats between
  34°S and 38°S, but one of its reports arrived at 51.9°S and its water at 19.07 °C was stored
  there, where the OISST analysis has 3.0 °C. The ship WLZ9WHS did the same with 18.6 °C at 53.1°S
  beside an analysis of 7.5 °C. A report whose surface water differs from the latest stored OISST
  grid by more than 10 °C is now dropped whole. In 30 days of reports no sound report differed by
  more than 7 °C. Where the grid has no value, under sea ice or at the coast, nothing is checked.
  Rows already stored are not removed.
- **An OSMC report with as many impossible values as possible ones is dropped whole.** The rule
  for garbled reports needed more values outside the ranges than inside. Three reports with one
  of each passed it: the buoy 6406525 with air at −83.61 °C beside a pressure of 1562.2 hPa at
  58.7°S, the buoy 7373181 with water at 27.69 °C beside 1319.0 hPa at 58.8°S, and the buoy
  6119424 with 928.5 hPa beside water at 54.1 °C at the South Pole. The value inside its range
  was stored each time. In 30 days of reports no other report had such a tie. A report with one
  bad value among two or more good ones is kept as before. Rows already stored are not removed.
- **A garbled OSMC report is dropped whole.** The drifting buoy 3269853 sent one report for
  2026-12-21 00:00 UTC with random numbers: water at −272 to 54 °C, salinity up to 164, air at
  361 °C, pressure 1128.5 hPa and depths down to 11,521 m. The range checks removed most of it,
  but the values that happened to fall inside a range were stored, such as 38.6 °C at 2,918 m and
  salinity 24.74 at 6,592 m. A report with more values outside the ranges than inside them is now
  dropped whole. A report with one bad value among good ones is kept as before.
- **OSMC drops a ship report placed south of 79°S.** Sea values from there were already dropped,
  but the weather values of the same report were kept. The ship VRLJ4 was stored with an air
  temperature of 29.0 °C at 80.1°S, 151.0°E on 2026-12-10, and the ship 9V3785 with 23.5 °C at
  81.0°S on 2026-12-01, both inside the continent. No ship can be there, so such a report has a
  wrong position and none of its values are stored. Weather values from other platforms south
  of 79°S are kept as before. Rows already stored are not removed.
- **A day that OISST, SMOS or SMAP publishes late is collected.** The collector only looked for
  times newer than the last one it had stored. The SMAP file for 2026-11-26 reached the CoastWatch
  server on 2026-11-29, a day after the file for 2026-11-27, and one installation never stored
  that day: its SMAP series has a hole there. Every check now also lists the last seven days of
  the source and fetches a time that is there but not stored. A late day that cannot be fetched
  does not fail the run; it is tried again at the next check. Holes older than seven days stay.
- **GOSUD values placed south of 79°S are dropped.** On 2026-12-10 the ship VRLJ4, sailing between
  10.5°S and 6.7°S, had one report at 80.1°S whose temperature was flagged good, and its 24.0 °C was
  stored as Antarctic sea temperature. South of 79°S is ice shelf or continent, and the OSMC
  collector already dropped sea values there; GOSUD now uses the same limit. Rows stored before
  this change stay in the database.
- **An HTML error page from an ERDDAP server is reported by its title.** The OSMC, GOSUD, Argo
  and ERDDAP grid collectors wrote the first 160 characters of the error page into the log and
  the run history. A 404 page from the OSMC server on 2026-12-07 was stored as
  `OSMC HTTP 404: <!doctype html><html lang="en"><head><title>...` with its style sheet. The
  failure now reads `OSMC HTTP 404: HTTP Status 404 – Not Found`, as other HTTP failures already
  did.
- **An HTTP 204 answer is read as no data, not as a failure.** aviationweather.gov answers a
  METAR request with no reports with HTTP 204 and an empty body. That body was read as broken JSON
  and the whole METAR run failed, also dropping the reports of the other request in the same run.
- **A JSON answer that cannot be read is reported with the name of its server.** An empty or
  broken body from a server that should send JSON was stored as a bare Python error. One
  installation recorded a METAR run as "JSONDecodeError: Expecting value: line 1 column 1
  (char 0)", with no hint which request had failed. The run now says
  "aviationweather.gov: the answer could not be read as JSON", in Korean or English.
- **OSMC drops profiling floats and checks drifters also when their type ends in "(GENERIC)".**
  The server sends `PROFILING FLOATS AND GLIDERS (GENERIC)` and `DRIFTING BUOYS (GENERIC)` beside
  the plain names, and the request filter, the float check and the stuck-drifter check matched
  only the plain names. One installation stored 2,018 depth values from float 7900717, which Argo
  already covers, and a buoy that mixed both names had the hours with the generic name left out
  of the stuck check. Rows stored before this change stay in the database.
- **A METAR with a mistyped altimeter setting no longer stores a wrong sea level pressure.** When
  the sea level pressure and the QNH of a report were more than 20 hPa apart, the QNH was always
  taken. One installation stored 1015.3 hPa for NZFX from two reports with `A2998 ... SLP810`
  while the stations next to it read 981 hPa: the altimeter setting was the wrong one. The QNH is
  now used only when the two are about 100 hPa apart, which is the wrongly decoded `SLP` group;
  for any other gap the pressure of that report is not stored.
- **A call budget or rate limit no longer lengthens the retry after a later error.** A run skipped
  for the Open-Meteo or Windy daily budget, or for an HTTP 429, counted as a failure in a row, so the
  first real error after it waited 2^n minutes instead of one. One installation showed two failures
  in a row for `gfs_grid` although it had only skipped two runs for the budget. Such a run now keeps
  the count as it was.
- **Old records are pruned once a day even when the program does not stay open for a day.** The
  daily clean-up started counting its 24 hours again at every start, so a program that was closed
  each evening, or restarted by an update, never reached it. One installation held 74 snapshots
  of each HYCOM layer and 6,038 collection runs where 60 and 5,000 are kept. The time of the last
  clean-up is now stored in the database, and a start more than a day after it prunes within a
  minute.

## [0.1.12] - 2026-11-16

This release fixes three faults found in the collected data: a METAR sea level pressure decoded
100 hPa off is no longer stored, the GFS air temperature on the hour is no longer replaced by the
forecast, and the Open-Meteo call budget is counted per UTC day. Version DOI:
https://doi.org/10.5281/zenodo.24269180 (concept DOI for all versions: 10.5281/zenodo.23937852).

### Fixed

- **A METAR sea level pressure decoded 100 hPa off is no longer stored.** The remark `SLP520` of a
  report carries only the last three digits, and the server guesses the leading one. Williams
  Field reported `SLP520` with QNH 956.1 hPa on 2026-11-15 and the answer gave 1052 hPa, which was
  stored as it came while the hours around it and McMurdo next to it read 955 to 957 hPa. When the
  sea level pressure of a report is more than 20 hPa away from its QNH, the QNH is stored instead.
  Values already stored stay as they are.
- **The GFS air temperature on the hour is no longer replaced by the forecast.** The forecast
  collection also returns the hours of the past day, and for the GFS model those rows share their
  key with the current values collected every 15 minutes. Every 3 hours the forecast therefore
  overwrote the current 2 m air temperature of each full hour and marked it as a forecast, so the
  GFS air temperature sheet and the period statistics had the other seven values at :00 but no air
  temperature. A forecast row now leaves a stored current value, observation or analysis in
  place, and the current value still replaces the forecast once its hour arrives. Hours already
  overwritten stay as they are.
- **The Open-Meteo call budget is counted per UTC day.** The program counted its daily budget by
  the computer's local date, while Open-Meteo's own limit and the troubleshooting table in the
  README reset at midnight UTC. In Korea the budget therefore started again at 15:00 UTC, nine
  hours away from the limit it is meant to guard. The count now starts again at midnight UTC. The
  size of the budget is unchanged.

## [0.1.11] - 2026-11-13

This release keeps collection going through network outages and storage failures: a source that
cannot reach its server is tried again within 5 minutes, a database that cannot be written no
longer stops a source until the next start, and the log records when the program starts and
stops. Version DOI: https://doi.org/10.5281/zenodo.24189873 (concept DOI for all versions:
10.5281/zenodo.23937852).

### Added

- **Start and stop are written to the log.** `monitor.log` records when the collecting program
  starts, with its version and process number, and when it stops. When the run before did not
  stop in the usual way, the next start says so and gives the time of the last collection attempt,
  so a gap in the data can be traced to the moment the program went away. `suya daemon` writes
  the same lines.
- **Errors nothing handled are written to the log.** An error that reaches the top of the window
  program, or that ends one of its threads, is recorded in `monitor.log` with its traceback and
  then reported the usual way.

### Changed

- **A source that cannot reach its server is tried again within 5 minutes.** A failed collection
  was repeated after 1, 2, 4, 8 … minutes up to the source's own interval, so after a long network
  outage a source could wait hours for its next attempt. A failure in which no request reached a
  server now waits 5 minutes at most, and as soon as one source collects again, the sources that
  were waiting for the same reason are woken straight away. A failure in which the server answered
  keeps the old schedule.
- **A long outage no longer fills the log.** While a source stays unreachable only its first
  failure is logged as a warning, and the log says when collection works again. A database that
  refuses writes is reported the same way: once, and once more when it accepts them again.
- **HYCOM, Open-Meteo Marine and Windy tell an unreachable server from a failed answer.** These
  collectors reported every failure alike. They now report "unreachable" when none of their
  requests reached a server, which is what the shorter retry above relies on.
- **The write-ahead log beside the database stays small.** SQLite cuts the `-wal` file back to
  16 MB after a checkpoint and no longer leaves it at its largest size.

### Fixed

- **A server that cannot be reached is given up on within about a minute.** Every request passed
  its own response limit (90 to 180 seconds, 900 for a download) in a way that also replaced the
  20-second limit for opening the connection, so three attempts at a server that did not answer
  the connection took up to 9 minutes before the failure was recorded. On 2026-11-13 one Open-Meteo
  run took 4 minutes 37 seconds to fail this way. The connection limit is 20 seconds again and the
  response limits are unchanged.
- **A write that failed midway is undone.** When a write to the database failed partway, on a full
  disk for example, the part already done stayed pending and was saved together with the next
  successful write. Each write is now saved whole or undone whole.
- **Collection goes on when the database cannot be written.** An error while saving the result of
  a run or the time of the next run ended that source's loop until the program was restarted, and
  an error in the daily clean-up ended the clean-up. Each loop now logs the failure and carries
  on, and the retry interval keeps growing from the loop's own count while the stored count cannot
  be updated.

## [0.1.10] - 2026-11-12

This release makes the update check dependable: a check that failed is repeated within minutes,
an interrupted download continues where it stopped, and nothing is installed without a SHA-256.
It also adds `suya update-check` and shows the last check in the Settings dialog. Version DOI:
https://doi.org/10.5281/zenodo.24157651 (concept DOI for all versions: 10.5281/zenodo.23937852).

### Added

- **`suya update-check`.** Prints this program's version, the latest release, whether it is newer
  and the link of the release. Nothing is downloaded or installed, and the exit code is 1 when the
  check failed.
- **The last update check in the Settings dialog.** A line shows when the last check ran, what it
  found (up to date, a new version, or the reason it failed) and when the next automatic check
  is due.
- **The update check is written to the log.** `monitor.log` records the latest release each check
  found, or the reason of a failure with the time of the next attempt.

### Changed

- **A failed update check is repeated soon.** Until now a check that failed was not repeated for a
  day and left no trace, so a copy that met GitHub's request limit at each daily check stayed on
  its old version. A failed check is now repeated after 10 minutes, then after 30 minutes, 1 hour
  and 2 hours, and every 2 hours after that until one succeeds; from the third failure in a row on,
  the status bar says so. Successful checks are 6 hours apart, no longer a day, and the schedule
  is compared with the clock every minute, so a computer that slept through a check catches up
  when it wakes.
- **The release page answers whenever the API does not.** The version was read from the release
  page only when GitHub's request limit was reached. It is now read from there after a server
  error, a failed connection or an answer that cannot be read as well.
- **An interrupted download continues where it stopped.** A download is tried up to three times and
  each try asks for the rest of the file (HTTP `Range`). The part already received is kept while
  the program runs, so the next check continues from it. A connection that stays silent for 60
  seconds counts as broken (15 minutes before). A file put together from parts whose SHA-256 is
  wrong is downloaded once more from the start, and an installer that was already downloaded and
  verified is not downloaded again when its installation is tried again.
- **Nothing is installed without a SHA-256.** A file that `SHA256SUMS.txt` did not list was
  installed unchecked. The update now stops with "The release's SHA-256 list has no entry for this
  file" before the installer is downloaded.
- **macOS: a copy that cannot replace itself says so before downloading.** A copy running from a
  temporary location (opened from the Downloads folder without being moved) or from a folder that
  is not writable (opened from the disk image) downloaded the whole disk image at every check and
  failed afterwards. It now names the reason and asks whether to open the download page.
- **The question about the download page is asked once.** A copy that cannot update itself, for
  example one installed with pip, asked at every automatic check. It now asks once for each
  version while the program runs; *Help ▸ Check for updates…* still asks every time.

## [0.1.9] - 2026-11-12

This release fixes the "Unhandled exception in script" window that could appear on Windows
while the monthly workbooks were being saved, removes the temporary files a failed save left
behind, and keeps the update check working when GitHub's API limit is reached. Version DOI:
https://doi.org/10.5281/zenodo.24149153 (concept DOI for all versions: 10.5281/zenodo.23937852).

### Changed

- **The update check works when GitHub's API limit is reached.** The check asks the GitHub API for
  the latest release, which allows 60 requests an hour for each address; when the limit was
  reached, the check stopped with "GitHub's request limit was reached". It now reads the version
  from the address the public release page `releases/latest` points to and builds the file links
  from the release naming. The download is still checked against `SHA256SUMS.txt`; when that file
  cannot be read, nothing is installed.

### Fixed

- **The "Unhandled exception in script" window on Windows.** When the program was closed, or a save
  ran past its time limit, while the monthly workbooks were being written, the program removed the
  temporary folder of the save but left the saving process running. That process finished its work,
  could not write its result file into the folder that no longer existed, and ended with
  `FileNotFoundError: [Errno 2] No such file or directory: '…\Temp\tmp…\result.json'` in an error
  window. The saving process is now stopped and waited for before its folder is removed, an
  unfinished `.tmp.xlsx` it leaves in the Excel folder is deleted, and a failure inside the saving
  process is passed back in the result file and shown in the status tab, not in an error window.
- **A save that was stopped is written again.** A save that was stopped or failed after its first
  workbook was complete could be taken for a finished one: when the Excel folder had been empty and
  no new data came in, the remaining workbooks were not written until the next data arrived. The
  mark of a finished save is now cleared when a save starts and set only when all workbooks are
  written.
- **Temporary files left behind by a failed save.** The workbook writer keeps the rows of every
  sheet in temporary files until the workbook is complete: up to 14 times the size of the finished
  workbook, 468 MB for one month of Argo levels in a measurement on 2026-11-12. When a save failed
  partway, for example because the disk filled up, these files stayed in the system's temporary
  folder and added up with every attempt. Each workbook now keeps its pieces in a folder of its own
  (`suya-excel-…`) that is removed whether the save succeeds or fails. A folder of that name older
  than a day, left by a process that was killed, is removed at the start of the next save. Files
  left by 0.1.8 and earlier carry no name of their own and are not touched; the disk cleanup of the
  operating system removes them.
- **A save no longer starts without room for it.** Before writing, the free space of the temporary
  folder and of the Excel folder is compared with what the largest workbook of the months to write
  needs: 20 times its size for the pieces and twice its size for the new file, at least 128 MB and
  32 MB. When it is short nothing is written and the status tab shows "Not enough disk space to
  save: … has … MB free, … MB needed".

## [0.1.8] - 2026-11-11

A new source, NOAA OSMC, adds the real-time in situ reports of drifting buoys, ice buoys, ships,
uncrewed surface vehicles and tagged animals south of 50°S to the database, the workbook, the
point inspector and the ion composition. Version DOI: https://doi.org/10.5281/zenodo.24131554
(concept DOI for all versions: 10.5281/zenodo.23937852).

### Added

- **A new source: real-time in situ reports from NOAA OSMC.** The collector `osmc` reads the
  dataset `OSMC_30day` of the OSMC ERDDAP server (the reports that reach the WMO Global
  Telecommunication System, CC0) south of 50°S every hour: sea-surface temperature and salinity,
  air temperature, dew point and sea-level pressure from drifting buoys, ice buoys, ships and
  uncrewed surface vehicles, and temperature and salinity at depth from tagged animals. Profiling
  floats are left out because the Argo collector already has them. The last 3 days are asked for
  every hour and all 30 days once a day, so late reports are picked up. A first run on 2026-11-11
  stored 46,096 values from 71 platforms. No key and no account are needed.
- **Quality rules for a source without flags.** OSMC carries no quality flags, so the values pass
  range checks only (water −3…40 °C, salinity 20–42 PSU, air −95…30 °C, sea-level pressure
  890–1070 hPa, a dew point above the air temperature drops both). Sea values south of 79°S are
  dropped, as are sea values of a drifting buoy that stayed within 0.002° for 12 hourly reports
  (stranded or recovered; values stored before the buoy was recognised are removed again) and
  reports dated more than 6 hours ahead. What these rules cannot catch stays in: a single warm
  report from an otherwise cold buoy, for example. Treat OSMC as unchecked observations.
- **OSMC in the workbook, the point inspector and the ion composition.** A new sheet, *OSMC obs*,
  holds one row per time, platform, position and depth. A click on the map lists the nearest OSMC
  surface values within 300 km and 30 days in the Surface tab, for comparison only: they are never
  chosen as the representative value. OSMC salinity is converted to ions like every other salinity.

## [0.1.7] - 2026-11-11

The ion composition now carries a salinity range check and a volume basis, the whole-area salinity
grids are converted to ions as well, and the surface values of Argo profiles come from the
quality-controlled levels. Version DOI: https://doi.org/10.5281/zenodo.24123936
(concept DOI for all versions: 10.5281/zenodo.23937852).

### Added

- **Salinity range check.** Every stored salinity is compared with the Southern Ocean range for its
  depth from Boyer and Levitus (1994), *Quality Control and Processing of Historical Oceanographic
  Temperature, Salinity, and Oxygen Data*, NOAA Technical Report NESDIS 81 (Appendix A, Table 3f;
  33 standard depths, each applied over the depth window the report defines). The verdict is kept
  in the new column `salinity_check` of `seawater_ions` (`ok`, `low`, `high`) and in the view
  `argo_level_ions`, and shown as a *Range check* column in the *Ion composition* sheet, the Argo
  levels workbook and both ion CSV exports. It is a label only: no value is dropped or changed.
  The ranges are broad on purpose, so only gross errors are caught. A new sheet, *Salinity
  ranges*, lists the table that was used.
- **Volume basis.** Where a salinity row has a temperature from the same source, place, level and
  time, the *Ion composition* sheet and `suya export ions` add that temperature, the density at
  1 atm (Millero and Poisson 1981) and the eight major ions in mmol/L. In-situ pressure is not
  included, and the cells stay blank without a paired temperature.
- `suya ions` takes `--temperature` (adds the density at 1 atm and mmol/L) and `--depth` (adds the
  range check); `--json` carries both.
- **Ion conversion of the whole-area grids.** The salinity grids behind the map (HYCOM salinity at
  each depth, SMOS, SMAP) are converted with the same factors as the point values.
  - Map: a *Show* box on the salinity layers reads the map as one of the eight major ions in g/kg
    or mmol/kg. The colours stay the same; the colour-bar ticks, the cursor value and the caption
    change.
  - Workbook: a new sheet, *Grid ions*, with one row per grid time for the whole area south of
    60°S and for each of the five sectors: valid cells, mean salinity, reference salinity, the
    eight ions in g/kg and mmol/kg and the range check for the layer depth. The *Info* sheet
    carries a note on it.
  - Database: the new view `grid_ions` gives the same rows. Nothing is stored for it; the amounts
    are computed from `grids` when read.
  - CSV: `suya export grid-ions --layer hycom_salt_0 --out salt0_ions.csv` and the menu entry
    *File > Export CSV > Current layer ions…* write every cell of the latest grid of a salinity
    layer with its ions. Other layers are refused.
  - The conversion is proportional to salinity, so the ions of a mean salinity equal the mean of
    the cell ions. The stored means have three decimals. There is no mmol/L here, because no
    paired temperature is used.

### Fixed

- **Argo surface values.** The surface temperature and salinity of a profile were taken from the
  first row the listing request returned for it. That request did not sort by pressure, did not
  read the pressure flag and did not separate ascending from descending casts, so the row was not
  always the shallowest good level. The surface values are now the shallowest quality-controlled
  level within 100 dbar of the stored profile, chosen separately for temperature and salinity,
  and the measurement row records that depth. The listed value is used only until the levels
  arrive. Rows written by earlier versions are corrected once, on the first collection after the
  upgrade. On a copy of a real database this changed 10 of 781 profiles: one surface salinity
  went from 27.581 to 33.995, and a salinity of 39.063 was removed because that profile has no
  usable value within 100 dbar.
- **GOSUD outages recorded as "no ship observations".** Every HTTP 404 from the GOSUD server was
  taken as an empty answer, including the 404 ERDDAP sends while it cannot find the dataset. A run
  two minutes after an HTTP 503 was therefore recorded as successful with no ships, while the runs
  before and after found five. Only the "no matching results" 404 now means no observations; any
  other 404 is recorded as a failure, as for Argo.

## [0.1.6] - 2026-11-10

The eight major ions are now derived from every stored salinity and kept in the database, the
workbooks and a new tab of the point window. Version DOI: https://doi.org/10.5281/zenodo.24106903
(concept DOI for all versions: 10.5281/zenodo.23937852).

### Added
- **Ion composition derived from salinity.** Every stored salinity is converted to the eight major
  ions (Cl⁻, Na⁺, SO₄²⁻, Mg²⁺, Ca²⁺, K⁺, HCO₃⁻, Br⁻) with the Reference Composition of Millero,
  Feistel, Wright and McDougall (2008, doi:10.1016/j.dsr.2007.10.001): reference salinity
  S_R = (35.16504 / 35) × S_P times each ion's mass fraction. These are derived values, not ion
  measurements; real seawater differs slightly, and the changed ratios in sea-ice brine or where
  river water or meltwater mixes in are not modelled.
- **A `seawater_ions` table that fills itself.** Triggers on `measurements` add, change and remove
  the ion row together with its salinity row, and salinity collected before the upgrade is filled in
  once when the database is first opened. Two views use no storage: `seawater_ions_mmol` gives the
  same rows in mmol/kg and `argo_level_ions` derives the ions of every Argo level when it is read.
  Salinity that a point query stores (dataset `point_query`) gets its ion row the same way.
- **An *Ion composition* tab** in the point window: reference salinity, chlorinity and ionic
  strength, fifteen components in g/kg, mmol/kg and mass share, and the eight major ions for each
  source's salinity. It reuses the Surface query, so it makes no extra calls.
- **Two new sheets in the monthly workbook**, *Ion composition* and *Ion factors*, and a note on the
  *Info* sheet saying the values are derived. The Argo levels workbook gains reference salinity and
  the eight ions in g/kg for every level.
- **Commands:** `suya ions 34.5` converts one salinity (`--json` for machine-readable output),
  `suya export ions` and `suya export argo-ions` write the derived values as CSV, and
  `suya self-test` now also checks that the database derives an ion row.

### Changed
- The Argo levels workbook is about 1.9 times larger and takes about 1.8 times longer to write
  because of the nine new columns (measured on 433,396 levels: 17.8 MB in 10.2 s before, 33.7 MB in
  17.8 s after). It is still written by the background process, so the window stays responsive.

## [0.1.5] - 2026-11-10

Updates now install themselves by default, and a clearer Open-Meteo budget message. Version DOI:
https://doi.org/10.5281/zenodo.24096560 (concept DOI for all versions: 10.5281/zenodo.23937852).

### Changed
- **Automatic updates are on by default** (`MONITOR_UPDATE_MODE=auto`): when the daily check finds a
  newer release, SUYA downloads the installer for this system, verifies it against the release's
  `SHA256SUMS.txt`, installs it and restarts; a 20-second prompt lets you postpone. *Settings ▸
  Updates* still offers *ask first* and *off*, and a choice saved there is kept. An unknown value of
  `MONITOR_UPDATE_MODE` now falls back to `auto`. `suya self-test` never checks for updates.

### Fixed
- The Open-Meteo budget message no longer reads "used up (5998/9000)" when the GFS map is held back by
  its 30 % reserve. It now names the calls needed and the share the map may use, for example
  "short (5998/6300 used, 613 calls needed; 30% of 9000 is kept for other sources)".

## [0.1.4] - 2026-11-08

Fixes to stored values: garbled METAR reports kept out of the temperature series, METAR pressure
stored under its own name, and a network outage no longer using up the daily call budget. Also a
Homebrew tap. Version DOI: https://doi.org/10.5281/zenodo.24054813 (concept DOI for all versions:
10.5281/zenodo.23937852).

### Added
- A Homebrew tap: `brew install --cask jongsu-king/suya/suya` installs the macOS disk image.

### Fixed
- Open-Meteo and Windy calls that never reached the server no longer count against the daily budget.
  During a long network outage the failed attempts used the budget up, so the GFS map stayed blocked
  after the connection came back. A failure after the server was reached still counts.
- Garbled METAR reports no longer reach the database as air temperature or dew point. NOAA's JSON
  turned `M048/M08` at Marambio into +48 °C and `M04/09` into a dew point of +9 °C above an air
  temperature of -4 °C. Values outside -95 to 30 °C and pairs with the dew point above the air
  temperature are dropped, and rows of this kind already stored are removed at the next collection.
- METAR pressure is stored as `sea_level_pressure` instead of `surface_pressure`. The value is the
  sea-level reduced pressure (SLP, or QNH when SLP is missing), so the South Pole read about 963 hPa
  under the same name as Open-Meteo's station-level 676 hPa. Rows already stored are relabelled at the
  next collection, and the station sheet in the monthly Excel file names the column sea-level pressure.

## [0.1.3] - 2026-11-05

A slim collector install and a container image, missed satellite days filled in, a monthly summary
sheet, map playback, and Argo profiles that no longer go missing. Version DOI: https://doi.org/10.5281/zenodo.23981834 (concept DOI for all
versions: 10.5281/zenodo.23937852).

### Added
- The collector installs without Qt. `pip install suya` (or the Git URL) now brings only httpx, numpy
  and XlsxWriter; the window needs the `gui` extra (`pip install "suya[gui]"`). `suya daemon`,
  `collect`, `export`, `excel-sync` and `self-test` work in the slim install, and `suya` alone says
  what is missing. A `Dockerfile` runs the daemon in a container with everything under `/data`.
  The single-instance lock falls back to an OS file lock when Qt is absent. CI checks the slim
  install and builds the image. The installers are unchanged.
- Every release build now installs its own installer on the runner and runs the installed copy's
  self-test before anything is attached: a silent install, self-test and silent uninstall on
  Windows (the same switches the in-app updater uses), mount, copy and run on macOS, extract,
  `install.sh` and run on Linux. The release job also refuses to publish if any of the four
  files the in-app updater looks for is missing.
- OISST, SMOS and SMAP fill in the days they missed. If the program was off or the server was down,
  the days that appeared in the meantime are fetched oldest first, three per run and up to seven
  days back, so the daily series keeps no holes after a short outage.
- A Homebrew cask (`packaging/homebrew/`) and a winget manifest set (`packaging/winget/`) for
  publishing on those channels.
- The map can step through time. A layer with two or more stored times shows a slider and a play
  button below the map, with the colour range fixed to the latest grid.
- A *Monthly summary* sheet opens each monthly workbook: samples, mean, minimum, maximum, standard
  deviation, first and last time per point, source and item, with last month's mean and the change.

### Changed
- The air-temperature tab lists the current values two per row. Four per row was wider than the
  panel in a narrow window, which cut off the values and the charts below them.
- The screenshots in the READMEs show the current window: legends above the charts and the air-temperature tab as it fits now.
- The first-run instructions describe macOS 15 and later, where right-clicking no longer gets past
  the warning: *System Settings ▸ Privacy & Security ▸ Open Anyway*.
- Closing the window while an update is being downloaded or installed now asks first. Closing used
  to cancel the update without a word and stop collection along with it.
- HYCOM jobs may run for 60 minutes (other sources keep 30). When the HYCOM server is slow, the
  grid job stops starting new variables after 20 minutes, keeps the layers it has and continues
  30 seconds later, so a slow day no longer ends in a timeout with nothing recorded.
- The test step in CI and in the release build stops after 15 minutes, so a stuck test fails
  instead of holding a runner for hours.
- The land outline on the map is built once and moved with a single transform, instead of being
  rebuilt point by point on every redraw. The drawing is unchanged.

### Fixed
- On Python 3.11, stopping the collector could hang when a manual collection was requested, or a
  job finished, at the same moment. `asyncio.wait_for` on that version drops a cancellation that
  arrives just as its inner task ends, so the job went on to its next long wait. The engine and the
  point queries now use `asyncio.timeout`. The installers and the container run on Python 3.12 and
  were not affected.
- On Linux with Python 3.11, playing the map through stored times could abort the program
  (`Fatal Python error: deallocating None`) while the land outline was being rebuilt. The outline is
  now built once, and the abort no longer appears in the test runs. The installers and the container
  run on Python 3.12 and were not affected.
- Argo profiles that came back empty are asked for again a day later, for as long as they are within
  the 30-day list. A profile the server had not finished indexing used to be stored as empty and
  never fetched again, so its levels stayed missing from the database and the Excel files.
- Argo treated every HTTP 404 as "no data", including the one ERDDAP sends while a dataset is
  briefly unavailable. Such an answer is now a failure that is retried soon: profiles are no longer
  marked empty during an outage, and a completely empty list is no longer reported as a success.

## [0.1.2] - 2026-11-05

The program now updates itself. Version DOI: https://doi.org/10.5281/zenodo.23967499 (concept DOI for all
versions: 10.5281/zenodo.23937852).

### Added
- WOA23 climatology profiles are kept in the database per grid point and month, so the
  vertical-profile tab shows the climatology at once for any point looked up before, even while
  the NCEI server is slow or down.
- Automatic updates. The program looks up the latest GitHub release 15 seconds after it starts and
  once a day; a new version is downloaded (Windows installer, macOS disk image or Linux archive for
  the running platform), verified against the release's `SHA256SUMS.txt`, installed and the program
  restarted. *Settings ▸ Updates* chooses between *do not check*, *notify and ask* (default) and
  *install automatically* (with a 20-second prompt to postpone); *Help ▸ Check for updates…* runs the
  check on demand. pip installations are only pointed to the download page. The Windows installer
  accepts `/relaunch=1` to start the program again after a silent update.
- Only one copy of the program runs per data folder: a second start (window or `suya daemon`)
  explains that SUYA is already running and exits instead of collecting everything twice.
- Native crashes are written to `crash.log` in the data folder (Python's fault handler), so a
  crash inside Qt or a driver leaves a trace to report.
- The vertical-profile note shows the mixed-layer depth of each profile (temperature criterion:
  0.2 °C from the 10 m value, de Boyer Montégut et al. 2004).
- Argo fetches up to 120 profiles per hourly run instead of 60, so the first day's backlog clears
  in about half the time.

### Changed
- When GitHub's request limit stops the update check, the status bar says so and tells how many
  minutes to wait, instead of showing the raw API response.
- Chart legends sit above the plot, outside the axes, so they never cover the data; the T-S
  diagram and the salinity profile were the worst affected.

### Fixed
- Error messages that carry another message inside them, such as Argo's "profile not found",
  are shown as readable text in both languages in the source table, the status bar and
  `monitor.log`, instead of the raw stored form. Collection failures are logged with the same
  words the program shows.
- A collection job that runs into the 30-minute limit is recorded as "stopped after 30 min
  without finishing" instead of an empty `TimeoutError:`; errors that carry no text show the
  error type alone.

## [0.1.1] - 2026-11-04

Bug-fix release. Version DOI: https://doi.org/10.5281/zenodo.23945830 (concept DOI for all
versions: 10.5281/zenodo.23937852).

### Added
- The About dialog and the built-in user guide show the Zenodo DOI and how to cite the program.
- Dependabot keeps Python packages and GitHub Actions versions current with one grouped
  pull request per week.
- Download buttons for each operating system at the top of both READMEs, and release notes that
  begin with a download table, so the installers are easy to find.

### Changed
- The program, `CITATION.cff`, `AUTHORS.md` and the READMEs cite the concept DOI
  (10.5281/zenodo.23937852), which always resolves to the latest archived release; the DOI of each
  version is listed next to it. A version DOI only exists after Zenodo has archived the release, so
  it can never be built into the program of that same version.

### Fixed
- The installed program rebuilt matplotlib's font cache on every start (about six seconds on macOS)
  because the frozen build pointed matplotlib at a temporary folder that was deleted on exit. The
  cache now lives in the user data folder (`matplotlib/` next to `antarctic.db`) and is reused.
- Once a detail tab showed a wrapped note or error line, its scroll area grew to the charts'
  preferred height instead of the visible height, so the bottom of the T-S diagram ended up below
  the window edge with no obvious scrollbar. Charts now report their minimum height as the
  preferred one and the vertical-profile tab shares the visible height between its charts.
- The vertical-profile tab could wait on HYCOM indefinitely while the HYCOM grid or profile
  collector held the host's connection slots. Point lookups now use their own small per-host
  lane, every source in a point lookup has a time limit (HYCOM 120 s, WOA23 60 s, others 90 s) after which
  the rest of the panel is shown with a "no answer" note, and a partial result is cached for
  two minutes instead of hours.
- Argo: a profile that ERDDAP listed but answered with "no matching results" (its per-file
  index was stale) was retried every cycle and marked the whole source as failing. Levels are
  now fetched by cycle range as a fallback, a profile that really has no levels is stored as
  empty and skipped, and the source only reports failure when nothing at all could be fetched.
- Time-series charts looked empty on the first day: a single sample, or a value isolated between
  gaps, cannot form a line. Such values are now drawn as dots, a one-time-step axis is centred on
  the sample, and a note says how many samples exist until the line fills in.

## [0.1.0] - 2026-11-04

First public release of **SUYA** (Antarctic Ocean Monitor).
Archived on Zenodo: https://doi.org/10.5281/zenodo.23937853 (concept DOI for all versions: 10.5281/zenodo.23937852).

### Added
- Continuous collection engine with per-source intervals, exponential back-off, rate-limit handling,
  persisted schedules across restarts, and a daily call budget for Open-Meteo.
- Data sources: NOAA METAR, Open-Meteo (GFS current, GFS/ECMWF/ICON/GEM/JMA forecasts, marine SST,
  ERA5 archive), OISST v2.1, MUR SST, SMOS and SMAP sea surface salinity, HYCOM ESPC-D-V02
  temperature and salinity at six depths plus 40-level profiles, Argo float profiles with QC flag
  filtering, GOSUD underway ship data, World Ocean Atlas 2023 climatology, and the official Windy
  Point Forecast API (optional key).
- SQLite store for measurements, gridded snapshots, Argo profiles and collection history.
- Monthly Excel database (`antarctic_db_YYYY-MM.xlsx`, `argo_levels_YYYY-MM.xlsx`) rebuilt
  atomically from SQLite whenever new data arrives.
- PySide6 desktop interface: south-polar stereographic map with eight layers and six HYCOM depths,
  click-anywhere point inspector (surface values, vertical profiles with T-S diagram, air temperature
  with model comparison, 30-day time series), area statistics, station and point tables,
  collection status and live log, CSV export.
- Korean and English interface, chosen on first start and switchable from the View menu.
- Command line: `gui`, `daemon`, `collect`, `export`, `excel-sync`, `sources`, `self-test`.
- Installer builds for Windows (Inno Setup), macOS (DMG) and Linux (tar.gz) via GitHub Actions.
- Citation metadata: `CITATION.cff` for GitHub's "Cite this repository" button and `.zenodo.json`
  for Zenodo DOI archiving of releases.
