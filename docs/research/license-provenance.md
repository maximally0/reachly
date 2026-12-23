# License provenance and release boundaries

Review date 23 December 2026 · [Source evidence](ecosystem.md) · [Reuse decisions](reuse-decisions.md) · [Collected third-party notices](THIRD_PARTY_NOTICES.txt)

## What the MIT grant covers

Reachly’s new first-party implementation uses MIT. Each included third-party package retains its own license. The starting [landing repository at 823ac77](https://github.com/maximally0/reachly-landing/tree/823ac77da32004d13aae5843769e964159c3f05b) had no root license in its tracked tree. The owner supplied it as the basis for this local extension. Its original source, sky paintings, wordmark and other supplied assets require confirmation that public distribution under the intended terms is authorized. Keep that evidence with the release record before publication. [GitHub’s licensing guide](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) explains why repository visibility alone is insufficient.

No private upstream permission letter, exception, assignment, grant of trademarks or alternative licensing agreement was included in the brief. No reviewed outbound implementation was copied or relicensed. The source matrix links to upstream code for independent review. Naming a provider does not mean the provider sponsors Reachly. An operator must separately check data licenses, processing rights, terms for API usage and email policy. Software notices cannot settle those questions.

## Reviewed project boundaries

Repository-wide license detection sometimes missed exceptions. The evidence below is pinned to the exact commits used in the [matrix](ecosystem.md), which lists the remaining inspected licenses per project.

| Upstream | Finding and consequence |
| --- | --- |
| Sellbird and Harvey | The [NOTICE](https://github.com/ethanplusai/sellbird/blob/b9787e43dd06f75fb000b42aab8cd611fd93abb4/NOTICE#L4) dates the switch to AGPL-3.0-only to version 0.4. Earlier Harvey releases through 0.3.x retained MIT. Do not apply that earlier license to later changes. |
| OpenGTM | [NOTICE](https://github.com/debpalash/OpenGTM/blob/d65322edd55ede3b5b22018295102aa4622f4ef5/NOTICE#L4) specifies AGPL version 3 and mentions separate commercial terms and contribution agreements. No alternative grant was available. |
| Jason AI | [MIT](https://github.com/reply-team/jason-ai/blob/dfa9ddcd0516a4886f46113ae069420b6e108116/LICENSE) covers source. [Trademark restrictions](https://github.com/reply-team/jason-ai/blob/dfa9ddcd0516a4886f46113ae069420b6e108116/TRADEMARKS.md#L14) cover names, logos and implied endorsements. |
| OpenOutreach | [eracle](https://github.com/eracle/OpenOutreach/blob/939cf15e60dbb788fce6761655ba4c7b349c1b97/LICENCE.md) uses Apache-2.0, [arctan-ai](https://github.com/arctan-ai/OpenOutreach/blob/be069bc1f8331e5d693f029a57c39d701c26d57d/LICENCE.md) publishes GPLv3 text and [sdntsng](https://github.com/sdntsng/openoutreach/blob/3a08eb410bd57ac1d36a7245693c92b6d957b570/NOTICE) carries an additional cold-cli attribution. Check child packages independently. |
| Outreach OS | Its [API manifest](https://github.com/Hussaincodes01/Outreach-OS/blob/fc70cf5e34e1407096df1ba5a5ead4be8b6ccade/apps/api/pyproject.toml#L11) explicitly says proprietary. No blanket permission follows from the public repository. |
| Crawl4AI | The [license tail](https://github.com/unclecode/crawl4ai/blob/67b33bd827ca110c171d1e28100c26c03de0946f/LICENSE#L54) adds visible attribution language to the Apache text. Recheck the exact version and placement before any direct inclusion. |
| Firecrawl, SearXNG, listmonk and OpenLeads | [Firecrawl’s application notice](https://github.com/firecrawl/firecrawl/blob/25528c1c5e872a67638ddabebeffc331f6d77db2/LICENSE#L663) says AGPL v3 or later. [SearXNG](https://github.com/searxng/searxng/blob/83df62b08fba75f8bc54de31e44a105291cbd125/LICENSE), [listmonk](https://github.com/knadh/listmonk/blob/5222a6e19b20cdb1295e4aebdbafd45c05080e63/LICENSE) and [OpenLeads](https://github.com/Samyrrrrrr990/openleads/blob/3248d3ac2ca2167626dc743f5ca961bb402bb37e/LICENSE) publish AGPLv3 text. Reachly does not bundle these engines. A separately installed search service remains the operator’s responsibility. |
| Reacher | The selected [license](https://github.com/reacherhq/check-if-email-exists/blob/f971568195740bf97f44658aa55384f4aff99ad3/LICENSE.md) and [self-hosting documentation](https://github.com/reacherhq/check-if-email-exists/blob/f971568195740bf97f44658aa55384f4aff99ad3/docs/self-hosting/licensing/README.md#L7) agree on MIT. Check old binaries and service contracts on their own terms. No verifier binary is redistributed. |
| Twenty | [License and application exception](https://github.com/twentyhq/twenty/blob/8d6570f0551c4816ce4757bfdb3592a7d8bf02f4/LICENSE#L2) describe an AGPLv3 core, explicitly designated MIT packages, an interface exception and separately licensed enterprise files. This is not a general exemption for copied backend source. |
| LiteLLM and Activepieces | Both have MIT-based cores with separate enterprise trees. Compare [LiteLLM root](https://github.com/BerriAI/litellm/blob/b79ab8167cc2a4558b077ce3bca4b4c1e88ee4ba/LICENSE) and [enterprise](https://github.com/BerriAI/litellm/blob/b79ab8167cc2a4558b077ce3bca4b4c1e88ee4ba/litellm/enterprise/LICENSE.md) with [Activepieces root](https://github.com/activepieces/activepieces/blob/80c4ea9af0208be9ddcf7a1ef66f127196130a73/LICENSE) and [enterprise](https://github.com/activepieces/activepieces/blob/80c4ea9af0208be9ddcf7a1ef66f127196130a73/packages/ee/LICENSE). Exclude all restricted paths. |
| Windmill | [LICENSE](https://github.com/windmill-labs/windmill/blob/dd4337e84394f3b81f2ad564f77cc2d00df3ca52/LICENSE#L9) distinguishes AGPL code, Apache-licensed clients and specifications, enterprise code and separately governed release binaries. Do not infer binary redistribution rights from source visibility. |
| MCP SDKs | The [TypeScript SDK](https://github.com/modelcontextprotocol/typescript-sdk/blob/67bff625f7b4ecdbc2de7be32a32c3a107b14566/LICENSE) is transitioning from MIT to Apache-2.0, with distinct documentation terms. Reachly uses the [Python SDK](https://github.com/modelcontextprotocol/python-sdk/blob/528341bdd3b0a60b68823050865b18243e6c49ac/LICENSE), and the installed Python distribution carries MIT. |
| Disposable domains | The [upstream blocklist](https://github.com/disposable-email-domains/disposable-email-domains/blob/5ce4fd9195ceb06aa0373f04d96f3542be626260/LICENSE.txt) describes CC0. The Python wheel’s own notice uses MIT and credits Dustin Ingram. Preserve the wheel notice. |
| proxy_tools | The 0.1.0 wheel metadata says MIT, but its [source header](https://github.com/jtushman/proxy_tools/blob/db43f1e35d4f90a65c5a4d56d9e9af88212ec6e6/proxy_tools/__init__.py#L7) and [repository text](https://github.com/jtushman/proxy_tools/blob/db43f1e35d4f90a65c5a4d56d9e9af88212ec6e6/LICENSE.txt) refer to BSD. The notice collection includes the BSD text. Review this older dependency when upgrading pywebview. |

## Direct dependencies by role

The authoritative package versions are in [uv.lock](../../uv.lock) and [package-lock.json](../../package-lock.json). The list below records licenses observed for the reviewed release environment. The generated notice index also covers installed transitive packages. A platform-specific lock entry need not be installed on the present machine.

| Role | Package terms | Distribution notes |
| --- | --- | --- |
| Web | Next, React, React DOM, Motion and Lenis use MIT. Tailwind and the Turbopack loader use MIT. Lucide combines ISC and inherited MIT notices. | Keep both parts of the installed Lucide license, the framework notices and any third-party terms shipped with runtime chunks. |
| Type and imagery | Geist and Geist Mono are under [OFL-1.1](https://github.com/vercel/geist-font/blob/d07fbc10040381664adb11ca590ba9402ee1914c/LICENSE.txt). Pillow uses [MIT-CMU](https://github.com/python-pillow/Pillow/blob/5452dbdf83a30dcec3ba6924d8532c5c4413b2e2/LICENSE). | Retain Vercel and basement.studio credit and the font terms. Do not sell a font by itself or reuse reserved names on unauthorized modifications. Pillow was evaluated and then removed. Icons come from the project SVG through sharp. See the [SIL license text](https://openfontlicense.org/open-font-license-official-text/). |
| Server and interfaces | FastAPI, Pydantic, argon2-cffi, Beautiful Soup and MCP use MIT. Uvicorn, HTTPX and idna use BSD-3-Clause. | Ship applicable notices for Python modules and their native extensions. The exact [Python license](https://docs.python.org/3.13/license.html) is sourced from the interpreter building the artifact. Retain its bundled component notices. |
| Verification and extraction | Protego uses BSD-3-Clause, dnspython uses ISC with historical credits, email-validator uses the Unlicense, defusedxml uses the PSF license and the disposable-domain package uses MIT. | Keep original text, especially the legacy DNS notices. The blocklist is data with its own provenance. |
| Security and scheduling | cryptography offers Apache-2.0 or BSD-3-Clause. tzdata ships Apache-2.0. certifi’s CA bundle carries MPL-2.0. | Both cryptography license files are kept. Preserve the Mozilla notice, exact source location and corresponding covered files when distributing. See [Mozilla’s FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/). |
| PostgreSQL extra | psycopg and psycopg-binary 3.3.11 declare LGPL-3.0-only. The binary wheel on Windows contains libpq, libcrypto and libssl. | Keep optional and separately installable. For a combined distribution, check [LGPL sections 4 and 5](https://choosealicense.com/licenses/lgpl-3.0/), provide GPL and LGPL texts, preserve users’ ability to replace and debug the library and satisfy corresponding-source requirements. Check client library notices separately. [Psycopg installation options](https://www.psycopg.org/psycopg3/docs/basic/install.html) and [PostgreSQL license](https://www.postgresql.org/about/licence/). |
| Desktop | pywebview uses BSD-3-Clause. Python.NET uses MIT. PyInstaller has a GPL exception for its bootloader, with separate Apache files. | The [PyInstaller exception](https://pyinstaller.org/en/stable/license.html) permits packaging an application under its own terms. It does not waive bundled dependencies’ requirements. The installed hooks package distinguishes standard GPL hooks and Apache runtime hooks. |
| Development and testing | Playwright and TypeScript use Apache-2.0. axe-core and its Playwright integration use MPL-2.0. ESLint, Prettier and type packages are development dependencies. | Build and test packages appear in the development inventory. They need not ship as executables in the product. Do not redistribute downloaded browser engines without reviewing their specific terms. |

## Windows WebView2

The pywebview 6.2.1 installation contained `Microsoft.Web.WebView2.Core.dll`, `Microsoft.Web.WebView2.WinForms.dll` and x86, x64 and arm64 WebView2 loader DLLs. Each matched a binary in the [Microsoft.Web.WebView2 1.0.3856.49 NuGet package](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3856.49) byte for byte. The package SHA-256 was `bc0f76eb911b569838dc4aa8f8d325269b966bedb592863d26211aef3a099f1a`. Its BSD terms and third-party notice are included as regeneration inputs. The SDK is distinct from the installed [Evergreen WebView2 runtime](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution). Adding an offline runtime installer would require its own review.

## Independent notice sources

The [supplement directory](../../scripts/notice-data) contains upstream legal texts only. It keeps regeneration independent of network access. The WebView2 source and hash appear above. For the rest, compare these originals before accepting an update.

- [proxy_tools BSD text](https://github.com/jtushman/proxy_tools/blob/db43f1e35d4f90a65c5a4d56d9e9af88212ec6e6/LICENSE.txt) matches the repository whose proxy module was byte-identical to the installed wheel after newline normalization.
- [SPDX GPL-3.0-only text](https://github.com/spdx/license-list-data/blob/main/text/GPL-3.0-only.txt) accompanies the installed LGPL notices.
- [PostgreSQL 18.4 copyright](https://github.com/postgres/postgres/blob/REL_18_4/COPYRIGHT) applies to the observed optional client library.
- [OpenSSL 3.5.10](https://github.com/openssl/openssl/blob/openssl-3.5.10/LICENSE.txt) and [OpenSSL 4.1.1](https://github.com/openssl/openssl/blob/openssl-4.1.1/LICENSE.txt) had matching Apache license texts. The first was present in the optional PostgreSQL wheel and the second in the cryptography build. CPython’s own terms are captured separately.

Some small npm distributions omit a standalone license file. The generator uses their project’s sibling license or README attribution and identifies that source in the index. It also collects license files under Next’s compiled dependency tree. Check the underlying package terms again when changing those fallbacks.

## Generating and checking notices

Run from the repository root in a clean checkout of the release tag on each target OS.

```sh
npm ci
uv sync --locked --all-extras
uv run --frozen --all-extras python scripts/notices.py
uv run --frozen --all-extras python scripts/notices.py --check
```

The [generator](../../scripts/notices.py) works offline after installation. It compares installed versions against the lockfiles, groups identical notice texts and stores only portable component names, versions and relative package filenames. It includes the Python interpreter terms, package notice files, font terms and supporting notices. Keep the resulting [notice file](THIRD_PARTY_NOTICES.txt) with distributed binaries. A package change can alter license text without changing its license identifier. Review the diff as part of an upgrade.

This inventory is intentionally broader than any single executable. It includes build tools and optional extras installed on the builder. It cannot automatically prove which native libraries, codec implementations, vendored fragments, platform frameworks, external model weights or container base layers were actually packaged. Compare every final archive or image against the inventory. For any missing component, obtain its exact license and applicable source or replacement information before publication. Generate a separate inventory for a different host or OS. The declaration for an uninstalled package is insufficient evidence for its binary.

## Release review

1. Record authorization to distribute the baseline website, branding and paintings, including any restrictions or exceptions. Keep evidence outside the public tree if confidential.
2. Keep [MIT notices](https://opensource.org/license/mit), [BSD conditions](https://opensource.org/license/bsd-3-clause), applicable [Apache notices and changes](https://www.apache.org/licenses/LICENSE-2.0) and other license texts attached to the shipped work. Retain the source for covered files where required.
3. If a later release includes copyleft code, evaluate the actual integration and distribution. For a modified network-facing AGPL program, check [section 13](https://choosealicense.com/licenses/agpl-3.0/) and offer corresponding source to interacting users when required. A network boundary alone is not a licensing conclusion.
4. Verify the release’s exact binary set. Exclude development caches, recordings of live workspaces, keys, profiles, prospect exports and research downloads. Validate that the notice file opens without an internet connection.
5. Keep provider policies, data provenance and approved account scope separate from software licensing. An API key is not evidence of a right to republish records or contact people.
