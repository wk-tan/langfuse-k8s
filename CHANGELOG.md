# CHANGELOG


## v1.15.0 (2026-04-22)

### Features

- Add workflow to destroy old playground Pulumi stack
  ([#89](https://github.com/Pulsifi/de-langfuse-k8s/pull/89),
  [`e729587`](https://github.com/Pulsifi/de-langfuse-k8s/commit/e729587f0f5bf73627ff27734b2e8fe9637c0a94))

* feat: add workflow to destroy old playground Pulumi stack

One-shot manual workflow to run `pulumi destroy` + remove stack on the old
  projects/playground/pulumi stack after migration to 2-stack deployment.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>

* chore: remove accidental .claude-shared submodule staging

* feat: add PR label 'sandbox destroy' trigger to destroy-old-stack workflow

---------

Co-authored-by: Claude Sonnet 4.6 <noreply@anthropic.com>


## v1.14.0 (2026-01-19)

### Chores

- Update author metadata to Data Engineering Team
  ([#58](https://github.com/Pulsifi/de-langfuse-k8s/pull/58),
  [`2ccf3f7`](https://github.com/Pulsifi/de-langfuse-k8s/commit/2ccf3f742a27245d28ae2e80fcf2494fc3b54155))

DA-900

### Features

- Standardize google client auth ([#60](https://github.com/Pulsifi/de-langfuse-k8s/pull/60),
  [`b0fdc19`](https://github.com/Pulsifi/de-langfuse-k8s/commit/b0fdc1964a25d45219fb5a5bc0d2f1be00cfc6e1))

DA-906


## v1.13.0 (2025-10-23)

### Features

- Optimize traces join in Playground dataset generator
  ([#57](https://github.com/Pulsifi/de-langfuse-k8s/pull/57),
  [`29630d8`](https://github.com/Pulsifi/de-langfuse-k8s/commit/29630d84f6f1ebe27f7488ad7312c072380029b3))

DA-815


## v1.12.0 (2025-10-23)

### Features

- Add pagination for fetching traces from langfuse in Playground
  ([#56](https://github.com/Pulsifi/de-langfuse-k8s/pull/56),
  [`3357c31`](https://github.com/Pulsifi/de-langfuse-k8s/commit/3357c31eaec76fbce35b6a4bf0f4b5d4e68fe61f))

DA-813


## v1.11.0 (2025-10-21)

### Features

- Reenable auto-migrate in production Langfuse webapp
  ([#55](https://github.com/Pulsifi/de-langfuse-k8s/pull/55),
  [`f100bec`](https://github.com/Pulsifi/de-langfuse-k8s/commit/f100bec750cc3756ddf8aaea2853d5fb19468a8d))

DA-803


## v1.10.2 (2025-10-08)

### Bug Fixes

- Playground dataset trace validation logic
  ([#54](https://github.com/Pulsifi/de-langfuse-k8s/pull/54),
  [`612d4af`](https://github.com/Pulsifi/de-langfuse-k8s/commit/612d4afe3a74899d952a909bec9d68f90b22fd41))

DA-802


## v1.10.1 (2025-10-06)

### Bug Fixes

- Disable auto migrate ([#53](https://github.com/Pulsifi/de-langfuse-k8s/pull/53),
  [`9bb442d`](https://github.com/Pulsifi/de-langfuse-k8s/commit/9bb442d5527904065f996391ef7894612aa9fd9b))

DA-800


## v1.10.0 (2025-10-03)

### Features

- Bump langfuse cluster to v3.114.0 ([#52](https://github.com/Pulsifi/de-langfuse-k8s/pull/52),
  [`33d8af9`](https://github.com/Pulsifi/de-langfuse-k8s/commit/33d8af91a60890b5fba73499e4daf95b179d42c2))

DA-789


## v1.9.0 (2025-10-03)

### Features

- Bump Langfuse version ([#51](https://github.com/Pulsifi/de-langfuse-k8s/pull/51),
  [`43bf082`](https://github.com/Pulsifi/de-langfuse-k8s/commit/43bf08264db2a55153dc5d49213db71a5892c259))

DA-789


## v1.8.1 (2025-10-01)

### Bug Fixes

- Add flush to langfuse async function ([#50](https://github.com/Pulsifi/de-langfuse-k8s/pull/50),
  [`f090511`](https://github.com/Pulsifi/de-langfuse-k8s/commit/f0905115dfed22b6ec8b3f28f30aca1943b2a19d))

DA-797


## v1.8.0 (2025-09-30)

### Features

- Implement async in LLM function call ([#49](https://github.com/Pulsifi/de-langfuse-k8s/pull/49),
  [`f51363e`](https://github.com/Pulsifi/de-langfuse-k8s/commit/f51363e7676bb55d2aaeb32ee95dd3a2741d4acd))

DA-788


## v1.7.0 (2025-09-24)

### Features

- Update openai dropdown in Playground ([#48](https://github.com/Pulsifi/de-langfuse-k8s/pull/48),
  [`f210cff`](https://github.com/Pulsifi/de-langfuse-k8s/commit/f210cff378f1e5dd3043d5d37b1ef9dd408e2044))

DA-788


## v1.6.0 (2025-09-22)

### Features

- Add openAI model ([#47](https://github.com/Pulsifi/de-langfuse-k8s/pull/47),
  [`11b6fb2`](https://github.com/Pulsifi/de-langfuse-k8s/commit/11b6fb254e841459d6b30da306f526694db61960))

DA-783


## v1.5.1 (2025-08-27)

### Bug Fixes

- Playground timeout and memory issue ([#45](https://github.com/Pulsifi/de-langfuse-k8s/pull/45),
  [`871979f`](https://github.com/Pulsifi/de-langfuse-k8s/commit/871979f760ba5897eb2f31745fa1aaf74fdb9a64))

DA-776


## v1.5.0 (2025-08-26)

### Features

- Implement dataset generator feature page
  ([#44](https://github.com/Pulsifi/de-langfuse-k8s/pull/44),
  [`a2a5cd9`](https://github.com/Pulsifi/de-langfuse-k8s/commit/a2a5cd933170773d4ef5f061c93f973d2b4d5d6c))

DA-772


## v1.4.0 (2025-08-22)

### Features

- Migrate gradio to niceGUI for playground
  ([#41](https://github.com/Pulsifi/de-langfuse-k8s/pull/41),
  [`0174168`](https://github.com/Pulsifi/de-langfuse-k8s/commit/0174168bfa4c584cfe8fb17f378ce3ba16ee8adf))

DA-768


## v1.3.0 (2025-08-14)

### Features

- Add upstream prompt dependencies ([#40](https://github.com/Pulsifi/de-langfuse-k8s/pull/40),
  [`1e6484f`](https://github.com/Pulsifi/de-langfuse-k8s/commit/1e6484f11d4968671b69cee5ea8d5e6da7241ad4))

DA-712


## v1.2.3 (2025-07-28)

### Bug Fixes

- Model dropdown value error ([#39](https://github.com/Pulsifi/de-langfuse-k8s/pull/39),
  [`01ddbea`](https://github.com/Pulsifi/de-langfuse-k8s/commit/01ddbea7c69ded2c1d7518deafd688fb72f231c1))

DA-731


## v1.2.2 (2025-07-14)

### Bug Fixes

- **ci**: Add missing envvar in prod cicd
  ([#38](https://github.com/Pulsifi/de-langfuse-k8s/pull/38),
  [`3ee7432`](https://github.com/Pulsifi/de-langfuse-k8s/commit/3ee7432f3813f420d461a5a2a1dea6cc233af56b))

DA-715


## v1.2.1 (2025-07-14)

### Bug Fixes

- **ci**: Add missing env var in prod cicd
  ([#37](https://github.com/Pulsifi/de-langfuse-k8s/pull/37),
  [`a755ad2`](https://github.com/Pulsifi/de-langfuse-k8s/commit/a755ad200c55ae2394864a46656494d8158aeb3f))

DA-715


## v1.2.0 (2025-07-14)

### Features

- Bump langfuse to 3.78.2 in production ([#36](https://github.com/Pulsifi/de-langfuse-k8s/pull/36),
  [`7b80292`](https://github.com/Pulsifi/de-langfuse-k8s/commit/7b802920af277e3a78b1c6fe1a23f0b88f68cfa5))

DA-715


## v1.1.0 (2025-07-14)

### Bug Fixes

- Semantic release cicd ([#35](https://github.com/Pulsifi/de-langfuse-k8s/pull/35),
  [`6592038`](https://github.com/Pulsifi/de-langfuse-k8s/commit/6592038a25e04feeabd7422a8681e587ebe3a3ae))

DA-711

### Features

- Add CAG dropdown ([#33](https://github.com/Pulsifi/de-langfuse-k8s/pull/33),
  [`8818fcf`](https://github.com/Pulsifi/de-langfuse-k8s/commit/8818fcfeeaf637d0e9fda9d184bdd04b7f99d80b))

DA-711

- Bump langfuse version to 3.78.2 ([#34](https://github.com/Pulsifi/de-langfuse-k8s/pull/34),
  [`f66edbd`](https://github.com/Pulsifi/de-langfuse-k8s/commit/f66edbd5903d702faabbdf7b1acaaa16b0a94d4d))

DA-715


## v1.0.0 (2025-06-30)

### Features

- Replace poetry with uv ([#31](https://github.com/Pulsifi/de-langfuse-k8s/pull/31),
  [`ea1f583`](https://github.com/Pulsifi/de-langfuse-k8s/commit/ea1f5833c77e0447a42d25d1c187794c2c89ffb1))

BREAKING CHANGE: replace pyenv and poetry with uv

DA-688

### Breaking Changes

- Replace pyenv and poetry with uv


## v0.5.1 (2025-06-13)

### Bug Fixes

- Langfuse worker version mismatch with langfuse web version
  ([#27](https://github.com/Pulsifi/de-langfuse-k8s/pull/27),
  [`91704fb`](https://github.com/Pulsifi/de-langfuse-k8s/commit/91704fb6e0c04973ea8a49abbd7811be6a62f2b3))

DA-700


## v0.5.0 (2025-06-09)

### Features

- Add missing environment variable in Langfuse to enable API key support.
  ([#23](https://github.com/Pulsifi/de-langfuse-k8s/pull/23),
  [`2695d31`](https://github.com/Pulsifi/de-langfuse-k8s/commit/2695d310ff5b0ac9bc8300e88cd53723c2c3df4b))

DA-696


## v0.4.0 (2025-06-06)

### Features

- Upgrade Langfuse to 3.66.1 ([#22](https://github.com/Pulsifi/de-langfuse-k8s/pull/22),
  [`2963b2f`](https://github.com/Pulsifi/de-langfuse-k8s/commit/2963b2fa0090c2d43ed3b0780641d4eb8461a4a1))

DA-692


## v0.3.0 (2025-06-06)

### Features

- Deploy latest Langfuse infrastructure ([#21](https://github.com/Pulsifi/de-langfuse-k8s/pull/21),
  [`45a3e19`](https://github.com/Pulsifi/de-langfuse-k8s/commit/45a3e19c60cc2b16e9b20cc0d8fe94634fc9dba8))

DA-694


## v0.2.0 (2025-06-05)

### Features

- Develop PMS Playground UI ([#6](https://github.com/Pulsifi/de-langfuse-k8s/pull/6),
  [`486c0b0`](https://github.com/Pulsifi/de-langfuse-k8s/commit/486c0b036605a15e30d3b3c1c75c3283aeb19a60))

DA-651


## v0.1.0 (2025-06-03)

### Continuous Integration

- Deprecate human annotation app ([#15](https://github.com/Pulsifi/de-langfuse-k8s/pull/15),
  [`bebecc2`](https://github.com/Pulsifi/de-langfuse-k8s/commit/bebecc2a949b32ff2eebe0b782d8d0d592c34e87))

DA-656

### Features

- Implement self-hosted Langfuse on GKE ([#16](https://github.com/Pulsifi/de-langfuse-k8s/pull/16),
  [`eb9a7fa`](https://github.com/Pulsifi/de-langfuse-k8s/commit/eb9a7faa087fabb684a393548b699c602cc4e3e4))

DA-646

- Implement self-hosted Langfuse on GKE ([#17](https://github.com/Pulsifi/de-langfuse-k8s/pull/17),
  [`df1599e`](https://github.com/Pulsifi/de-langfuse-k8s/commit/df1599e43e301c01f0fdef34b920e43d2239e792))

DA-646

- Implement self-hosted Langfuse on GKE ([#18](https://github.com/Pulsifi/de-langfuse-k8s/pull/18),
  [`9776f51`](https://github.com/Pulsifi/de-langfuse-k8s/commit/9776f51b770d472b3038ca3058f359622bf65d68))

DA-646

- Implement self-hosted Langfuse on GKE ([#19](https://github.com/Pulsifi/de-langfuse-k8s/pull/19),
  [`6ed3031`](https://github.com/Pulsifi/de-langfuse-k8s/commit/6ed3031bf01e63cd1c5a40522040ef9728cc91f2))

DA-646

- Implement self-hosted Langfuse on GKE ([#20](https://github.com/Pulsifi/de-langfuse-k8s/pull/20),
  [`4f6d28b`](https://github.com/Pulsifi/de-langfuse-k8s/commit/4f6d28bcc1e817be3a053acfe01dff8f3fe11066))

DA-646

- Implement self-hosted Langfuse on GKE ([#5](https://github.com/Pulsifi/de-langfuse-k8s/pull/5),
  [`03d22e6`](https://github.com/Pulsifi/de-langfuse-k8s/commit/03d22e69b494bf908080837f3697888e08030915))

DA-646

- Provision human annotation app ([#2](https://github.com/Pulsifi/de-langfuse-k8s/pull/2),
  [`874123e`](https://github.com/Pulsifi/de-langfuse-k8s/commit/874123e75f7008a92a0ef21b2ad32f2d385c8f7f))

DA-563
