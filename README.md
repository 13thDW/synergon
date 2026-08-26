# Synergon

A federation of machines. Multi-machine task orchestrator for homelabs and small teams.

Send tasks to the right machine based on its capabilities — GPU, RAM, role, tags. SSH-native, zero infrastructure, works with what you already have.

## Install

```bash
pip install synergon
```

## Quick start

```bash
# Add machines to your federation
synergon add friday 192.168.1.152 -u whaler -k ~/.ssh/id_rsa -r coding -t gpu -t primary
synergon add bastion 192.168.1.211 -u ghost -k ~/.ssh/bastion_key -r server -t monitoring

# See your federation
synergon machines

# Send a command to a specific machine
synergon send "df -h" --to bastion

# Auto-route by task type (picks machine with GPU + most RAM)
synergon send "nvidia-smi" --type inference

# Check what ran
synergon history
```

## How it works

Synergon connects your machines over SSH. No daemons, no servers, no ports to open — if you can `ssh` into a machine, Synergon can use it.

Each machine registers its capabilities (RAM, GPU, OS, disk) and role. When you send a task, Synergon routes it to the best-fit machine based on the requirements.

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   friday    │     │   jarvis    │     │   bastion   │
│  M1 Max 32G │     │  i9 16G     │     │  i5 16G     │
│  role:coding│     │  role:voice │     │  role:server│
│  gpu:metal  │     │             │     │  ubuntu     │
└──────┬──────┘     └──────┬──────┘     └──────┬──────┘
       │                   │                   │
       └───────── SSH ─────┴───────── SSH ─────┘
                           │
                    ┌──────┴──────┐
                    │  synergon   │
                    │  CLI        │
                    └─────────────┘
```

## Requirements

- Python 3.11+
- SSH access to your machines (keys recommended)
- macOS or Linux

## License

MIT
