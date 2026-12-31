# Agentract

**A decentralized security framework for AI agents, combining smart contract policy enforcement with distributed transaction authorization.**

## Overview

What happens when an AI agent proposes a transaction that it was never authorized to make?

Agentract is an experimental environment for investigating this question. It uses an invoice payment workflow to compare different execution models, from direct transactions to a distributed authorization mechanism backed by on-chain policies.

## How It Works

In the protected execution flow:

1. The owner defines and signs an authorized task.
2. The AI agent generates a proposed transaction without access to signing keys.
3. Independent validators evaluate the proposal against the authorized task.
4. A relayer submits the transaction with the required approvals to a smart contract, which enforces the on-chain policies before execution.

The prototype compares three authorization models:

| Model | Authorization |
| --- | --- |
| Direct | Transaction execution without independent validator approval |
| Single validator | Approval from one validator, with on-chain policy enforcement |
| Quorum | Approval from at least two of three validators, with on-chain policy enforcement |

An interactive web console allows users to compare these models under normal conditions, simulated prompt injection, validator compromise, and service outages. It exposes transaction outcomes, validator decisions, and execution timings.

## Tech Stack

- **Smart contracts:** Solidity, Ethereum, Foundry (Anvil)
- **Backend:** Python, FastAPI, Web3.py
- **Frontend:** React, TypeScript, Vite
- **AI inference:** Ollama (Qwen2.5)
- **Infrastructure:** Docker, Docker Compose

## Getting Started

**Prerequisites:** Git, Docker, and Docker Compose v2.

```bash
git clone https://github.com/Mestafa24/Agentract.git
cd Agentract
docker compose build
docker compose up -d
```

Once the services are running, open [http://localhost:8080](http://localhost:8080).

The prototype can be explored using predefined test proposals without downloading an AI model. To enable local LLM inference, start Ollama and download the configured model:

```bash
docker compose --profile ai up -d ollama
docker compose exec ollama ollama pull qwen2.5:1.5b
```

To stop the services, run `docker compose --profile ai down`.

## Project Structure

```text
Agentract/
├── backend/      # Agent, validators, relayer, and API
├── contracts/    # Solidity smart contracts and contract tests
├── frontend/     # Web interface
├── scripts/      # Build and development utilities
├── tests/        # Python tests
├── Dockerfile
└── compose.yaml
```

## License

Distributed under the [MIT License](LICENSE).