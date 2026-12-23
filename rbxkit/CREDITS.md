# Credits

Everything in RBXKit that somebody else has made. All other files are own work, see [LICENSE](LICENSE) and [LICENSE-ASSETS](LICENSE-ASSETS).

Whoever brings in a foreign file adds one line here in the same change: the file or folder, what it is, author and licence, where it comes from with the commit, and the SHA-256 of the file when it was not changed. `node scripts/check-kit.mjs` compares the lines with the files. Allowed are MIT, Apache-2.0, BSD, ISC, 0BSD, Unlicense and CC0, and CC BY for texts and data. Not allowed are GPL code, code without a licence and packs with unclear terms.

## Files in the kit

| File or folder | What | Author, licence | From | SHA-256, or what was changed |
|---|---|---|---|---|
| `core/ServerScriptService/Kit/Libraries/ProfileStore.luau` | ProfileStore 1.0.3, saving | loleris (MAD STUDIO), Apache-2.0 | https://github.com/MadStudioRoblox/ProfileStore, commit `45c9847cbcf1fc260369c50eb335aba7c35aecdd` | `ad43737203688b8e88cab34ebe8c483000c157e53bfb41e35f1b49ee89d0c95f` |
| `core/ReplicatedStorage/Kit/Libraries/Trove.luau` | Trove 1.8.0, cleaning up | Stephen Leitnick, MIT | https://github.com/Sleitnick/RbxUtil, `modules/trove`, commit `5437776752daaeb2f6e43b23c03be2ee5af71a56` | `6037d12780509f4d7b6119c437b29918f230c2b90344247d591c58179ecef4b1` |
| `core/ReplicatedStorage/Kit/Libraries/Signal.luau` | Signal 2.0.3, own events | stravant and Stephen Leitnick, MIT | https://github.com/Sleitnick/RbxUtil, `modules/signal`, commit `5437776752daaeb2f6e43b23c03be2ee5af71a56` | `a2c3a044ad291f1b8ea7d9ab38147d0ca8807c22532a45f31f33c79b89b74124` |
| `core/ReplicatedStorage/Kit/Libraries/spr.luau` | spr 2.1.0, springs | Fractality, MIT | https://github.com/Fraktality/spr, commit `665be1721c2a85e5cdfd9d44888d85dfc920626a` | `e9d7de59a2dec0253ff74a61d8f2584619d9ba1f7823067837e57f9352937976` |
| `data/api/lints/` | Lint rules for the Roblox engine | Roblox Corporation, MIT; the texts about old names CC BY 4.0 | https://github.com/Roblox/roblox-api-lints, `src`, commit `456484168ad03415ea335c1f5e3ed11c358488da` | `api/generated.luau` was made again for engine 0.751 with the project's own script, the rest is unchanged |
| `data/api/roblox.d.luau` | Types of the Roblox engine | JohnnyMorganz (luau-lsp), MIT; the texts from the Creator Documentation of Roblox, CC BY 4.0 | https://github.com/JohnnyMorganz/luau-lsp, `scripts/globalTypes.PluginSecurity.d.luau`, version 1.71.0 | `d3134643e2438b5de9302a6e1d51944d3ab7f56e8fdd3d69b7185ccf4cf36a00` |
| `data/api/engine.json` | Names of classes, properties and enums | facts from the public list of the engine, Roblox Corporation | `https://setup.rbxcdn.com/`, engine 0.751 | short form, made by `scripts/lib/check/api-make.mjs` |

## Assets with a number

Pictures, sounds, models and animations that lie on Roblox and are named by their number in the files of the kit. Each number needs a line here or an entry with author and licence in a list in `data/`.

| Number | What | Author, licence | Used in |
|---|---|---|---|
| `world/meshes.json`, packs `synty_...`; the same numbers in `data/meshes.json` | 287 low poly meshes and the single shapes of trees, kerbs, rocks and hills (Synty Nature, City and four Dungeon packs) | Synty Studios, given away by the account Roblox; store pages 6933438443, 6933556508, 6934021345, 6933905899, 6933790012, 6934081776: "officially licensed for use in any Roblox game"; staff, 10 June 2021, https://devforum.roblox.com/t/1283755: "completely free to use in anything you want to create on Roblox" (read 2026-12-23) | world kit. Only in games on Roblox; the kit holds numbers, never the files |
| `forms` `body-soft`, `body-softer` in the same lists (pack `roblox_bodies`) | the plain limbs of two free characters, Oakley (125) and Claire (128), from which `person` in the world kit is put together | account Roblox (id 1) in the Marketplace, price 0. The same standing as `bodies` below: no page says in one sentence that a game may name their limbs; it is common practice. `World.new({ finish = false })` makes people of parts | world kit, piece `person` |
| The same lists, packs `duvall_...`, `station_props`, `city_...`, `forest_pack` | 35 single pieces of house, station, street and wood | account Roblox; addresses and words of each pack stand under `packs` (read 2026-12-23) | world kit, on the same terms |
| `data/meshes.json`, `cc0-...` | 294 pieces by Kay Lousberg, Kenney and Polygonal Mind, CC0 1.0 | the addresses stand under `packs`; changed: size, colours, painted shade | nowhere yet: they have no number and are not in this package |
| `data/meshes.json`, `apache-...` | 69 pieces of the open project "Chop Chop" | Unity Technologies and contributors, Apache-2.0, https://github.com/UnityTechnologies/open-project-1; changed: size, colours, painted shade | nowhere yet: they have no number and are not in this package |
| `slots`, `free` and `bodies` in `data/people.json` | Hats, hair, beards, clothes and two bodies for the people | account Roblox (id 1) in the Marketplace; the engine puts them on through `HumanoidDescription`. No page says in one sentence that people of a game may wear them; it is common practice. No film or brand items, none of other players | `Kit/People` |
| `animations` in `data/people.json` | Standing, holding, waving; emotes | account Roblox; the first eight are printed for use in own games on https://create.roblox.com/docs/animation/using (read 2026-12-23), the emotes have the same standing as the clothes | `Kit/People` |

The creatures in `data/creatures.json`, their stories, the clothes and faces of the people and the drawn pictures named in `data/pictures.json` are own work. The picture files are not in this package.

## Programs the kit loads

`rbx doctor --fix` loads Lune, Rojo, luau-lsp, Lute and selene from their own release pages, each with its own licence. They are not part of this package. Name, version, licence, address and checksum of each file are in [data/tools.json](data/tools.json).

## Licence texts

### MIT

For Trove and Signal: Copyright © 2026 Stephen Leitnick. For spr: Copyright (c) 2023 Fractality. For the lint rules: Copyright (c) 2026 Roblox Corporation. For luau-lsp: Copyright (c) 2022 JohnnyMorganz.

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

### Apache-2.0

For ProfileStore.

```text
                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

   TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

   1. Definitions.

      "License" shall mean the terms and conditions for use, reproduction,
      and distribution as defined by Sections 1 through 9 of this document.

      "Licensor" shall mean the copyright owner or entity authorized by
      the copyright owner that is granting the License.

      "Legal Entity" shall mean the union of the acting entity and all
      other entities that control, are controlled by, or are under common
      control with that entity. For the purposes of this definition,
      "control" means (i) the power, direct or indirect, to cause the
      direction or management of such entity, whether by contract or
      otherwise, or (ii) ownership of fifty percent (50%) or more of the
      outstanding shares, or (iii) beneficial ownership of such entity.

      "You" (or "Your") shall mean an individual or Legal Entity
      exercising permissions granted by this License.

      "Source" form shall mean the preferred form for making modifications,
      including but not limited to software source code, documentation
      source, and configuration files.

      "Object" form shall mean any form resulting from mechanical
      transformation or translation of a Source form, including but
      not limited to compiled object code, generated documentation,
      and conversions to other media types.

      "Work" shall mean the work of authorship, whether in Source or
      Object form, made available under the License, as indicated by a
      copyright notice that is included in or attached to the work
      (an example is provided in the Appendix below).

      "Derivative Works" shall mean any work, whether in Source or Object
      form, that is based on (or derived from) the Work and for which the
      editorial revisions, annotations, elaborations, or other modifications
      represent, as a whole, an original work of authorship. For the purposes
      of this License, Derivative Works shall not include works that remain
      separable from, or merely link (or bind by name) to the interfaces of,
      the Work and Derivative Works thereof.

      "Contribution" shall mean any work of authorship, including
      the original version of the Work and any modifications or additions
      to that Work or Derivative Works thereof, that is intentionally
      submitted to Licensor for inclusion in the Work by the copyright owner
      or by an individual or Legal Entity authorized to submit on behalf of
      the copyright owner. For the purposes of this definition, "submitted"
      means any form of electronic, verbal, or written communication sent
      to the Licensor or its representatives, including but not limited to
      communication on electronic mailing lists, source code control systems,
      and issue tracking systems that are managed by, or on behalf of, the
      Licensor for the purpose of discussing and improving the Work, but
      excluding communication that is conspicuously marked or otherwise
      designated in writing by the copyright owner as "Not a Contribution."

      "Contributor" shall mean Licensor and any individual or Legal Entity
      on behalf of whom a Contribution has been received by Licensor and
      subsequently incorporated within the Work.

   2. Grant of Copyright License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      copyright license to reproduce, prepare Derivative Works of,
      publicly display, publicly perform, sublicense, and distribute the
      Work and such Derivative Works in Source or Object form.

   3. Grant of Patent License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      (except as stated in this section) patent license to make, have made,
      use, offer to sell, sell, import, and otherwise transfer the Work,
      where such license applies only to those patent claims licensable
      by such Contributor that are necessarily infringed by their
      Contribution(s) alone or by combination of their Contribution(s)
      with the Work to which such Contribution(s) was submitted. If You
      institute patent litigation against any entity (including a
      cross-claim or counterclaim in a lawsuit) alleging that the Work
      or a Contribution incorporated within the Work constitutes direct
      or contributory patent infringement, then any patent licenses
      granted to You under this License for that Work shall terminate
      as of the date such litigation is filed.

   4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding those notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.

      You may add Your own copyright statement to Your modifications and
      may provide additional or different license terms and conditions
      for use, reproduction, or distribution of Your modifications, or
      for any such Derivative Works as a whole, provided Your use,
      reproduction, and distribution of the Work otherwise complies with
      the conditions stated in this License.

   5. Submission of Contributions. Unless You explicitly state otherwise,
      any Contribution intentionally submitted for inclusion in the Work
      by You to the Licensor shall be under the terms and conditions of
      this License, without any additional terms or conditions.
      Notwithstanding the above, nothing herein shall supersede or modify
      the terms of any separate license agreement you may have executed
      with Licensor regarding such Contributions.

   6. Trademarks. This License does not grant permission to use the trade
      names, trademarks, service marks, or product names of the Licensor,
      except as required for reasonable and customary use in describing the
      origin of the Work and reproducing the content of the NOTICE file.

   7. Disclaimer of Warranty. Unless required by applicable law or
      agreed to in writing, Licensor provides the Work (and each
      Contributor provides its Contributions) on an "AS IS" BASIS,
      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
      implied, including, without limitation, any warranties or conditions
      of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
      PARTICULAR PURPOSE. You are solely responsible for determining the
      appropriateness of using or redistributing the Work and assume any
      risks associated with Your exercise of permissions under this License.

   8. Limitation of Liability. In no event and under no legal theory,
      whether in tort (including negligence), contract, or otherwise,
      unless required by applicable law (such as deliberate and grossly
      negligent acts) or agreed to in writing, shall any Contributor be
      liable to You for damages, including any direct, indirect, special,
      incidental, or consequential damages of any character arising as a
      result of this License or out of the use or inability to use the
      Work (including but not limited to damages for loss of goodwill,
      work stoppage, computer failure or malfunction, or any and all
      other commercial damages or losses), even if such Contributor
      has been advised of the possibility of such damages.

   9. Accepting Warranty or Additional Liability. While redistributing
      the Work or Derivative Works thereof, You may choose to offer,
      and charge a fee for, acceptance of support, warranty, indemnity,
      or other liability obligations and/or rights consistent with this
      License. However, in accepting such obligations, You may act only
      on Your own behalf and on Your sole responsibility, not on behalf
      of any other Contributor, and only if You agree to indemnify,
      defend, and hold each Contributor harmless for any liability
      incurred by, or claims asserted against, such Contributor by reason
      of your accepting any such warranty or additional liability.

   END OF TERMS AND CONDITIONS

   APPENDIX: How to apply the Apache License to your work.

      To apply the Apache License to your work, attach the following
      boilerplate notice, with the fields enclosed by brackets "[]"
      replaced with your own identifying information. (Don't include
      the brackets!)  The text should be enclosed in the appropriate
      comment syntax for the file format. We also recommend that a
      file or class name and description of purpose be included on the
      same "printed page" as the copyright notice for easier
      identification within third-party archives.

   Copyright [yyyy] [name of copyright owner]

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
```
