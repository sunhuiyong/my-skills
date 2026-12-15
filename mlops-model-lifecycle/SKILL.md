---
name: mlops-model-lifecycle
description: "Use when managing ML/LLM lifecycle work: model/dataset discovery, local inference, serving, evaluation, experiment tracking, model registry, quantization, and related operational workflows."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [mlops, huggingface, llama-cpp, evaluation, wandb, inference]
    related_skills: []
---

# MLOps Model Lifecycle

## Overview

This umbrella covers the practical lifecycle around models and experiments: discover artifacts, run or serve models, evaluate behavior, track experiments, and publish/reuse outputs.

## When to Use

- Hugging Face model/dataset search, download, upload, or metadata operations.
- Local GGUF inference and llama.cpp usage.
- LLM evaluation harnesses, dashboards, sweeps, registries, and W&B artifacts.
- Serving/inference setup, quantization, and performance troubleshooting.

## Workflow

1. Identify the model, dataset, framework, hardware, and desired output.
2. Check prerequisites and authentication before long downloads or runs.
3. Use small smoke tests before full evaluations or training/serving jobs.
4. Record exact commands, versions, paths, ports, metrics, and artifact IDs.

## Specialist Notes

Tool-specific migrated instructions are in `references/<old-skill>.md`; support files are under `references/<old-skill>/...`.

## Common Pitfalls

- Starting large jobs before verifying environment and credentials.
- Mixing model formats (HF safetensors vs GGUF vs quantized serving artifacts).
- Reporting metrics without command/config provenance.

## Verification Checklist

- [ ] Environment, credentials, and hardware assumptions were checked.
- [ ] A smoke test or status check ran.
- [ ] Artifacts/metrics include paths, IDs, or URLs.
