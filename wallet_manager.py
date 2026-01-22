from web3 import Web3
from config import SONEIUM_RPC

class Wallet:
    def __init__(self, private_key: str, rpc_url: str):
        self.private_key = private_key
        self.web3 = Web3(Web3.HTTPProvider(rpc_url))
        self.account = self.web3.eth.account.from_key(private_key)
        self.address = self.account.address

    def get_balance(self):
        return self.web3.eth.get_balance(self.address)

    def get_balance_eth(self):
        return self.web3.from_wei(self.get_balance(), 'ether')

    def __repr__(self):
        return f"<Wallet {self.address}>"
