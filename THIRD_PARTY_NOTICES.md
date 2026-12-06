# Third-party notices

The root [MIT License](LICENSE) applies only to original project software.
Third-party code, model weights, datasets, recordings, simulator assets and
derived materials retain their separate terms. This is a research inventory,
not legal advice. Do not relicense upstream materials.

## Models, simulators and datasets

| Component | Upstream and exact recorded identity | License / attribution | Permission and tracked material | Open issue |
|---|---|---|---|---|
| Qwen3-32B | [Model repository](https://huggingface.co/Qwen/Qwen3-32B), experiment revision `9216db5781bf21249d130ec9da846c4624c16137` | Model card and repository identify Apache-2.0; retain upstream notices and attribution. | Model weights are not tracked. Prompts, sanitized metadata and selected responses are tracked. Apache-2.0 permits use, modification and redistribution with license/notice and modification requirements. | Confirm the license files at the exact checkpoint revision before redistributing model files or substantial derivatives. |
| all-MiniLM-L6-v2 | [Sentence Transformers model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), recorded revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | Model card identifies Apache-2.0. Preserve attribution and notices. | Weights are not tracked; the pinned model identifier/revision is used by retrieval metadata. | Confirm exact downloaded artifact digest when preparing a new model cache. |
| OpenVLA-OFT LIBERO Spatial checkpoint | [Checkpoint](https://huggingface.co/moojink/openvla-7b-oft-finetuned-libero-spatial-object-goal-10), recorded revision `638918f3d1c2e43a39a8a20772bdb8b91835e4b7` | Model card identifies MIT for this checkpoint. The upstream [OpenVLA code](https://github.com/openvla/openvla) and [OFT implementation](https://github.com/moojink/openvla-oft) include their own notices; base-model and training-data terms may also apply. | Weights are not tracked. Identifiers and execution metadata are tracked. MIT permits modification/redistribution subject to retaining notice and disclaimer. | Exact code commit, base-model dependencies and checkpoint redistribution status need verification before a checkpoint mirror is made. |
| LIBERO code | [LIBERO repository and LICENSE](https://github.com/Lifelong-Robot-Learning/LIBERO/blob/master/LICENSE) | Repository code is MIT; preserve copyright/license notices. | No complete LIBERO source tree is intentionally vendored. Project records refer to task IDs and simulation assets. | Exact commit used for each historical source recording is not consolidated. |
| LIBERO demonstration datasets | [LIBERO README](https://github.com/Lifelong-Robot-Learning/LIBERO#license) states CC BY 4.0 for datasets. Hugging Face dataset cards are reported as Apache-2.0 in [upstream issue #150](https://github.com/Lifelong-Robot-Learning/LIBERO/issues/150). | Conflicting upstream statements; CC BY 4.0 requires attribution, license link and indication of changes; Apache-2.0 has notice and modification requirements. | Original benchmark data are not bundled as a complete dataset. Derived run identifiers and records exist. | Upstream maintainers must clarify the dataset license before redistributing or preparing derived datasets. Do not assume either license resolves the conflict. |
| MuJoCo | [Google DeepMind MuJoCo](https://github.com/google-deepmind/mujoco), historical runtime versions not consolidated | Source code is Apache-2.0; documentation, images and videos in upstream `doc/` are CC BY 4.0. Preserve applicable notices. | No MuJoCo binary is intentionally vendored. Derived simulation measurements and references are tracked. | Exact runtime version and source asset license must be tied to each replay before claiming a complete asset inventory. |
| robosuite | [robosuite LICENSE](https://github.com/ARISE-Initiative/robosuite/blob/master/LICENSE), historical runtime version not consolidated | MIT, with an explicit notice that it includes a partial MuJoCo implementation under Apache-2.0. Preserve both sets of notices if code is redistributed. | No complete upstream robosuite distribution is intentionally vendored. Some historical records contain simulator configuration or derived artifacts. | Identify exact runtime revision and inspect any copied source or model assets before public redistribution. |
| Simulator/task assets and recordings | LIBERO task files, generated MuJoCo XML/BDDL, execution recordings and derived HDF5 | Terms depend on the specific source and any embedded third-party assets; no single SPDX license applies. | Source recordings and large benchmark assets are not included as a complete public dataset. Some historical/configuration records and derived measurements are tracked. | Source ownership, privacy and redistribution rights require dataset-owner clearance. |

## Locked Python dependencies

The lockfiles pin the public CPU and plotting environments. The following
license identifiers/names were checked against installed wheel metadata in the
validated Python 3.12 environments. They are dependency notices, not licenses
for this repository. Preserve each upstream package's license and notices when
redistributing its wheel or binary. Where metadata did not provide a stable
SPDX expression, the status is explicitly unresolved.

| CPU lock package and version | Wheel metadata license |
|---|---|
| anyio 4.16.0; attrs 26.1.0; filelock 4.3.1; referencing 0.37.0; rpds-py 2026.9.1 | MIT |
| certifi 2026.11.20 | MPL-2.0 |
| colorama 0.4.6 (Windows marker) | BSD-3-Clause |
| click 8.5.1; fsspec 2026.9.0; httpcore 1.0.9; idna 3.20 | BSD-3-Clause |
| h11 0.16.0 | MIT |
| h5py 3.12.1 | BSD-3-Clause |
| httpx 0.28.1 | BSD-3-Clause |
| huggingface-hub 1.33.0; tokenizers 0.22.2 | Apache-2.0 |
| hf-xet 1.8.0 (platform marker) | Apache-2.0 |
| jsonschema 4.19.1; jsonschema-specifications 2025.9.1 | MIT |
| numpy 1.26.4 | BSD-3-Clause; binary distribution may bundle separately licensed numerical libraries (see its wheel notices) |
| packaging 26.4 | Apache-2.0 OR BSD-2-Clause |
| PyYAML 6.0.4 | MIT |
| tqdm 4.70.1 | No SPDX/license classifier in installed metadata; upstream notice still needs recording. |
| typing-extensions 4.16.0 | PSF-2.0 |
| matplotlib 3.11.2 | PSF-2.0 |
| networkx 3.7; contourpy 1.4.0; cycler 0.12.1; kiwisolver 1.5.1; python-dateutil 4.0.0 | BSD-family; exact SPDX expressions should be confirmed from each pinned wheel notice. |
| pandas 3.1.1 | BSD-3-Clause |
| pillow 13.0.0 | MIT-CMU |
| pytest 9.2.0; iniconfig 2.3.1 | MIT |
| fonttools 4.69.1; tzdata 2026.6 | No SPDX/license classifier in installed metadata; exact upstream wheel notices need recording. |
| pluggy 1.7.0; pyparsing 3.3.3 | MIT |
| Pygments 2.21.0 | BSD-2-Clause |

Exact pins and platform markers live in
[`requirements-m4-cpu.lock`](requirements-m4-cpu.lock) and
[`visualization/requirements-lock.txt`](visualization/requirements-lock.txt).
The separate GPU inference stack (including PyTorch and vLLM) is not pinned by
these CPU locks, so its complete license/SBOM inventory and reproducible CUDA
compatibility matrix remain unresolved. No locked dependency source package is
vendored in the repository.

## Attribution and redistribution notes

- Include upstream license and copyright notices when redistributing covered
  software or model files. Mark modifications when required by the license.
- Do not redistribute source recordings, human-review submissions, benchmark
  demonstrations, simulator assets or model weights unless their owners'
  current terms clearly permit it.
- The final dataset DOI and a package-level manifest are not available yet.
  Dataset availability and controlled-input limits are described in
  [`DATA_LICENSE.md`](DATA_LICENSE.md).
