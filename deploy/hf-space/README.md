---
title: ForgeAI
emoji: 🛠️
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
short_description: The agent that builds, tests and repairs agents
---

ForgeAI turns a one-paragraph brief plus a folder of documents into a tested agent and an honest
quality report. This Space shows the two committed demo runs (HR policy assistant, ship-spares
procurement assistant) and lets you chat with the generated agents.

Source, reports and full run artifacts: https://github.com/JamesKevinJones/forgeai

Runs on CPU with `gemma3:4b` through Ollama, so a chat answer takes about a minute. New builds are
disabled here (a full factory run is ~30 minutes of GPU time); run them locally from the repository.
