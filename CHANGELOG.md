# Changelog

## [0.10.0](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.9.1...v0.10.0) (2027-01-01)


### Features

* **blueprint:** add hot water charge to target temperature ([c2dbc58](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/c2dbc585d035a87f70a0fd667db3b10ab43bd38e))

## [0.9.1](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.9.0...v0.9.1) (2026-12-21)


### Bug Fixes

* log why the portal rejected the login when adding or re-authenticating ([f3f4c86](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/f3f4c8678f2fd9996cc0bf2ebd10df0f8fbfbf81))

## [0.9.0](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.8.4...v0.9.0) (2026-12-17)


### Features

* **blueprint:** German version of the PV surplus hot water blueprint ([383ad81](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/383ad817e7e3be841276558aa3b4e9650f6a099a))


### Bug Fixes

* name the portal page and its message when the login form comes back ([d509d0a](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/d509d0a90f2adb997aee497f39cedda8703bc62e))

## [0.8.4](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.8.3...v0.8.4) (2026-12-06)


### Bug Fixes

* stop unpacking DeviceInfo when registering system devices ([74a2041](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/74a204127d8c24edb1f50bf25091b2883274554f))

## [0.8.3](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.8.2...v0.8.3) (2026-12-04)


### Bug Fixes

* do not skip values over read errors that are not about a value ([13e3eb6](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/13e3eb6be21410c4304f280241f4c28e0b8c5f1b))
* release the portal session when setup fails after the first refresh ([9a5def0](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/9a5def0659950d025e05dc270a758763a8bc9236))
* replace a portal session the keep-alive finds gone ([6996b65](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/6996b658a57ae100e7f6c2b1c23e75434ac362f8))
* **tests:** disable respx pytest plugin to keep httpx import order stable ([9c03bdf](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/9c03bdf796c051b676288995ecd648ea29967986))

## [0.8.2](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.8.1...v0.8.2) (2026-11-23)


### Bug Fixes

* keep the last fault result while the token awaits renewal ([ca2e0b0](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/ca2e0b0c09120a4b25af4529fbe533a82410f76f))

## [0.8.1](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.8.0...v0.8.1) (2026-11-21)


### Bug Fixes

* never log in or touch the session from the fault read ([40e8c69](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/40e8c6911caa97d632e53d0d450002a5beb25af7))

## [0.8.0](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.7.2...v0.8.0) (2026-11-21)


### Features

* add fault binary sensor and fault code sensor read every 10 minutes ([06ba279](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/06ba27978341c61f4c39c19e1b1a42d40a2189a4))
* **api:** read fault messages with the portal's payload, without SessionId ([9c9c6c9](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/9c9c6c90f53b86055866be0b796766731816939b))
* **diagnostics:** include the last fault response per system, redacted ([d4f26f3](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/d4f26f329947a2bf8b3a20e4da06e141ef93eda9))

## [0.7.2](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.7.1...v0.7.2) (2026-11-21)


### Bug Fixes

* **redact:** blank SystemName in fixtures, diagnostics and write history ([1060360](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/106036094c7bd10a030e050190a0635c6bb7a497))

## [0.7.1](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.7.0...v0.7.1) (2026-11-21)


### Bug Fixes

* do not confirm a revert on a stale read of the pre-write value ([721fc36](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/721fc36f870f14b675b1549317965e6b305cce43))
* size the settle window as one poll interval plus 30 s, at least 300 s ([c29f96b](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/c29f96bdf4f871308329544d926c6eb2ec997529))
* wait for a settle window before a write counts as not applied ([bcf5850](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/bcf5850fe4e7c3d65cafbfd89536fd339c587605))

## [0.7.0](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.6.1...v0.7.0) (2026-11-21)


### Features

* add blueprint for a hot water charge on PV surplus ([5273396](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/5273396c7c89ec567aee85baecea87986db4684c))
* add icon translations for entities without a device class ([061cffd](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/061cffd0b4ad6b3a108e214d91ee0cc791f3a60b))
* **coordinator:** keep the raw parameter description ([b4bf389](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/b4bf3897a0df9a138bcd085f4fc2541d70dcf126))
* **diagnostics:** add the redacted raw description and current values ([e80abca](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/e80abca4d85441401cde51b451151fc488fc04aa))
* **event:** add write-result event entity ([7db80fb](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/7db80fb8addf18497015d0344af19276b2be0799))
* file curated controls as primary entities instead of configuration ([8466607](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/846660734fef52ebcebe1243f3fdfcbb080cdaa0))


### Bug Fixes

* **event:** isolate write pipeline from failing event listeners ([9b380bf](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/9b380bf2f43b5c3e543c13fb272ceaeecc52f1cd))
* limit the registry cleanup to expert numbers and selects that became sensors ([28d32cb](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/28d32cb0bd5f17fb83c6532c1bd2e3192dcc72cc))
* **log:** keep the system name out of the description change log line ([30ce0c3](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/30ce0c38d7fe2b33df918910f9c0286c25921fc1))
* **log:** keep the system name out of the remaining log lines ([2cbcb3d](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/2cbcb3d0c659f56b8084681544574328fd112565))
* **manifest:** declare the climate integration category ([de0eb48](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/de0eb48951eb2db4f7d2d0a745f8446299152ef9))
* **redact:** close leak paths found in review ([a4d17ed](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/a4d17ed15e3d81facd5408e1fe5a230d20360e5a))
* remove entities left behind when a parameter moved to another platform ([9a44921](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/9a449213c037844ed5b766d31c245caea68dea15))

## [0.6.1](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.6.0...v0.6.1) (2026-11-05)


### Bug Fixes

* activate the bundle on every poll ([b65d771](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/b65d771816c1d4f09d51a007f2e10fa45692249f))
* close the portal session when Home Assistant stops ([1da2baa](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/1da2baaeb628560f7e6ef8b2f0ee5525f59481d2))

## [0.6.0](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.5.0...v0.6.0) (2026-11-04)


### ⚠ BREAKING CHANGES

* expert parameters that were number or select entities become sensor entities. The sensor is a new entity and starts disabled, like every expert entity. If you had enabled an expert number or select, its value disappears after the update: the old entity is marked as no longer provided, and the new sensor has to be enabled by hand under Settings > Devices & services > Wolf SmartSet > Entities.

### Features

* expert parameters are read-only ([63b128c](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/63b128cf9ee9f4138ac5b2dcc47df08bdb886fe6))


### Bug Fixes

* raise the wolflink repair issue from the entry state only ([0af710e](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/0af710eed2c542a05866b913869522e41a73c065))

## [0.5.0](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.4.0...v0.5.0) (2026-10-27)


### Features

* gateway connectivity binary sensor ([e63cc11](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/e63cc118888ca4c3e836e6ea1ab1fb4d9cc652f1))
* reconfigure flow for the system selection ([95c9bda](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/95c9bdabe86787696b7f5a844226afd476569ddf)), closes [#19](https://github.com/tibuntu/homeassistant-wolf-smartset/issues/19)

## [0.4.0](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.3.0...v0.4.0) (2026-10-26)


### Features

* ship the Wolf brand icon and logo in brand/ ([d949295](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/d9492953b763caf2910bfbb17b1ff60cfa9c6254))


### Bug Fixes

* translation keys for the time program selectors ([e0b859a](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/e0b859aa8d878d5094e933acbac01a4d355cd599))

## [0.3.0](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.2.1...v0.3.0) (2026-10-26)


### Features

* map the time program selector (ControlType 13) to a select entity ([c3fceae](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/c3fceae48b52d009dfed5c2890bdf1c8ac1b3c1d))
* stable translation keys for curated parameters ([a55ede0](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/a55ede0ae363a3e04e0960bbf43bb6d8ade007e1))

## [0.2.1](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.2.0...v0.2.1) (2026-10-26)


### Bug Fixes

* use the authorization code of a still valid IdentityServer session ([45acb88](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/45acb88863d9391ecad6cb6cca41147ba0fe51c5))

## [0.2.0](https://github.com/tibuntu/homeassistant-wolf-smartset/compare/v0.1.0...v0.2.0) (2026-10-25)


### Features

* block repeated logins after a failure, typed Maintenance error ([26490e4](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/26490e4e4119134c36b71be62be537ac75328b03))
* brand icons in a light and a dark variant ([bdc9629](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/bdc9629808c0f92ccfec5ae6c855b716d8b43c3b))
* keep the redacted write response in the history record ([04d56c2](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/04d56c2cd8b460df9853e8e4ff71154564a417f9))
* read-only MVP of the wolf_smartset integration ([522ae33](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/522ae336a647f86c3f226aa91bf67e5ffe68bdb3))
* write pipeline with dry run, no-op check, rate limit, lock, history and undo ([b540cee](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/b540cee4c6ac88660b6c35c40a3be9da4df21408))


### Bug Fixes

* blank values of identifying parameters when recording fixtures ([58a23fb](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/58a23fbab1791d82ab9109cf8759cd8fc28af3c8))
* count a rejected fresh token as a failed login ([641b1d5](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/641b1d56dd59ead0972cd9b72c564cfe0711ec04))
* count the hourly write budget from the persisted history ([c1e7c82](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/c1e7c82cc6fc8159908a68fd144a05e4ad9f9bc8))
* failed writes count towards the hourly budget ([962e6e5](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/962e6e5c07c0cc4de4d065263a28a2e708e91ed5))
* keep written values for 30 s and record confirmed/read_back explicitly ([c31b7b0](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/c31b7b093ffbab9d60c705ff5a664c9810aeb52c))
* known switches need write access, otherwise they are enum sensors ([36dd355](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/36dd355977405a54603260e1156032464181fe53))
* no-op check accepts comma decimals like validation does ([32e2853](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/32e2853c9f9312e9a68dd813c1e024a906a043f7))
* numeric inputs without a step width are sensors, no step fallback ([f4fdad8](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/f4fdad80d3362b96136726597510c72a946584cc))
* own HTTP client and via_device_id instead of deprecated APIs ([f9f840f](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/f9f840fa17a89ab58ebd18509603471052227955))
* raise the wolflink issue only for the same account ([a295026](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/a2950267b2db54fc4bdd9dba77a93f9af94e9211))
* read the schema configuration, drop the prefix device rule, version 0.2.0.dev1 ([378b3f7](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/378b3f7c9fd3ad246e76a76ebf162adb7d19f69a))
* redact every identifying key in stored write responses ([1364abd](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/1364abd186ab84b1ff671d2ffff6d271abec188d))
* refuse writes while the access level is unknown ([7ff7ef7](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/7ff7ef723cd020f8471b84ba13574d75a08c4900))
* skip tabs without a BundleId instead of guessing 1000 ([57f2dca](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/57f2dcad6385b86ee7de1cb59dcafe8e0a45d7cd))
* snapshot state class, device by ValueId prefix, Wolf labels, sensible defaults ([ae0cf2a](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/ae0cf2aae3edabf4fd15c2b9867dfc89dd8b9bca))
* the login block survives Home Assistant restarts ([b94c4f3](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/b94c4f379542a1981e735ca64b720b610ad96548))
* translated error for unparsable numbers, no signed zero ([0c915a0](https://github.com/tibuntu/homeassistant-wolf-smartset/commit/0c915a0a9a9a34aeb7e252b5d82101ed81d84c6b))
