# Models Directory

No large AI weights are downloaded into this repository by default.

- `catalog.json` and `registry.py` document the audited open-source models, their exact license terms, commercial-use rules, and compatibility with the local Ryzen 5 5500U / 13.85 GB RAM / 2 GB UMA iGPU / 22.78 GB free disk workstation.
- When connecting a remote GPU worker or adding local CPU ONNX voices (e.g., `Piper TTS` ~60-100 MB per voice), place downloaded checkpoints inside `models/weights/` (which is gitignored).
