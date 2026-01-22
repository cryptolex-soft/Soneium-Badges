# Soneium Badges

Automated tool for interacting with protocols in the Soneium network.

## Description

The project automates interaction with various DeFi protocols in the Soneium network, including:
- **Sonus Protocol** - swaps and staking
- **WaveX Protocol** - trading and liquidity
- **SoneFi Protocol** - swap aggregator

## Project Structure

```
.
├── config.py              # Protocol configuration
├── main.py                # Main entry script
├── wallet_manager.py      # Wallet management
├── data/                  # Wallet data
│   ├── privatekeys.txt    # Private keys
│   └── proxies.txt        # Proxies (optional)
├── database/              # Database
│   └── wallet_database.py # Wallet state management
├── protocols/             # Protocol implementations
│   ├── sonus.py
│   ├── wavex.py
│   └── sonefi.py
└── utils/                 # Utilities
    ├── check_wallet_balances.py
    ├── contracts.py
    └── usdc_refill.py
```

## Installation

1. Clone the repository:
```bash
git clone <your-repo-url>
cd "Soneium Badges"
```

2. Create a virtual environment:
```bash
python -m venv venv
venv\Scripts\activate  # Windows
```

3. Install dependencies:
```bash
pip install web3 requests
```

4. Create data files:

**data/privatekeys.txt** - one private key per line:
```
0x1234...
0x5678...
```

**data/proxies.txt** (optional) - one proxy per line:
```
http://user:pass@proxy1:port
http://user:pass@proxy2:port
```

## Configuration

Configure parameters in [config.py](config.py):

- `SONEIUM_RPC` - Soneium network RPC endpoint
- `ACTIONS_TIMER` - delay between transactions [min, max] in seconds
- `WALLETS_TIMER` - delay between wallets [min, max] in seconds
- `SONUS_TO_SWAP` - % of ETH balance to swap in Sonus [min, max]
- `SONUS_ALT_TO_SWAP` - % of token balance to swap in Sonus [min, max]

## Usage

Run the main script:
```bash
python main.py
```

The script will:
1. Load wallets from `data/privatekeys.txt`
2. Check balances
3. Request confirmation to proceed
4. Execute protocols sequentially for each wallet
5. Save progress to the database

## Database

The project uses SQLite to track completed protocols. The database is automatically created on first run in `data/wallets.db`.

## Security

⚠️ **IMPORTANT:**
- Never publish `privatekeys.txt` and `proxies.txt` files
- Sensitive data files are automatically ignored by git
- Keep backup copies of private keys in a secure location
- Do not share logs containing addresses and transactions

## Logging

Logs are saved to:
- `main.log` - main log
- `sonus_protocol.log` - Sonus protocol log

## Requirements

- Python 3.8+
- web3.py
- requests
