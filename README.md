# Touchline Kenya Football

Touchline is a private prototype for clip-linked football match tagging and statistics. The existing match centre includes the Nairobi United vs Tusker highlights fixture, and this repository carries the work-in-progress Bandari vs Gor Mahia automated analysis.

Read [START HERE](START%20HERE.md) for the local preview and current state. [CLAUDE PROMPT](CLAUDE%20PROMPT.txt) is the continuation brief.

[Player stat definitions](STAT-DEFINITIONS.md) describes the counting rules behind the Players screen and what needs additional collection.

The full Bandari broadcast and ONNX weights are stored with Git LFS. After cloning, run:

    git lfs pull

The footage is from the Kenyan Premier League YouTube broadcast listed in the handoff. The model files retain their upstream AGPL-3.0 licensing. The Bandari possession figures and event suggestions are unverified. The copied JSONL outputs are a snapshot, and some runs may be incomplete.
