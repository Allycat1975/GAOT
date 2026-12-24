---
name: harvest-candidate-1b0b408babca7702
type: decision
tags: [harvest-candidate, guardian-signal]
relevance: [ceo-genesis-holdings]
strength: 4
date: 2026-09-01
source-session: [CLAUDE] 4db3bb0e 2026-09-01
source-queue: QUEUE_2026-09-01_0700.md
status: pending-approval
---

# Harvest candidate (decision)

Clear answer now that I've read the actual config (`hardhat.config.js` + `.env` + `package.json`): **Right now it's on Sepolia â€” Ethereum's Layer-1 testnet** (chainId **11155111**), via an Infura RPC. That's where all nine contracts and the one AGORA graduation live. The config also defines two other networks: - **Ethereum mainnet** (chainId **1**) â€” the configured *production* target (`deploy:mainnet` script exists, and `founderPortfolio.js` lists a "Mainnet + enterprise licensing" mileston...
