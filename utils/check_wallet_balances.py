from utils import contracts
from web3 import Web3

# Названия токенов и decimals — можно добавить сюда нужные
TOKENS = {
    contracts.SONUS: {"name": "SONUS", "decimals": 18},
    contracts.USDC: {"name": "USDC", "decimals": 6},
    contracts.ASTR: {"name": "ASTR", "decimals": 18},
}

TOKEN_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function"
    }
]

def check_wallet_balances(wallets):
    print("\n📊 [CHECK] Балансы всех кошельков:\n")
    for wallet in wallets:
        address = wallet.address
        web3 = wallet.web3

        eth_balance = web3.eth.get_balance(address) / 1e18
        print(f"💼 {address} | ETH: {eth_balance:.6f}")

        for token_address, token_data in TOKENS.items():
            token_contract = web3.eth.contract(
                address=Web3.to_checksum_address(token_address),
                abi=TOKEN_ABI
            )
            raw_balance = token_contract.functions.balanceOf(address).call()
            normalized_balance = raw_balance / (10 ** token_data["decimals"])
            print(f"   └ {token_data['name']} ({token_address}) : {normalized_balance:.6f}")
    print("-" * 60)
