# New Developer Laptop Onboarding Checklist

## Prerequisites
1. Install Python 3.12 or 3.13.
2. Run `python3 kurulum.py --demo --yes` to verify offline model checksums and demo indexing.
3. Run `python3 calistir.py --json doctor --verify-models --check-staleness` to confirm a clean `ready` state.
4. Connect your local MCP host using `python3 calistir.py agent-config`.
