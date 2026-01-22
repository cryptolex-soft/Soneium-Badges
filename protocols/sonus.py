import time
import random
import logging
from web3 import Web3
from config import SONUS_TO_SWAP, SWAP_TARGET_TOKENS, SONUS_ALT_TO_SWAP, ACTIONS_TIMER
from utils import contracts
import requests
from database.wallet_database import WalletDatabase

# Настройка логирования
logging.basicConfig(filename='sonus_protocol.log', level=logging.INFO, format='%(asctime)s - %(message)s')

SWAP_ABI = [
    {
        "inputs": [
            {"internalType": "uint256", "name": "amountOutMin", "type": "uint256"},
            {"internalType": "address[]", "name": "path", "type": "address[]"},
            {"internalType": "address", "name": "to", "type": "address"},
            {"internalType": "uint256", "name": "deadline", "type": "uint256"}
        ],
        "name": "swapExactETHForTokens",
        "outputs": [{"internalType": "uint256[]", "name": "", "type": "uint256[]"}],
        "stateMutability": "payable",
        "type": "function"
    },
    {
        "inputs": [
            {"internalType": "uint256", "name": "amountIn", "type": "uint256"},
            {"internalType": "uint256", "name": "amountOutMin", "type": "uint256"},
            {"internalType": "address[]", "name": "path", "type": "address[]"},
            {"internalType": "address", "name": "to", "type": "address"},
            {"internalType": "uint256", "name": "deadline", "type": "uint256"}
        ],
        "name": "swapExactTokensForETH",
        "outputs": [{"internalType": "uint256[]", "name": "", "type": "uint256[]"}],
        "stateMutability": "nonpayable",
        "type": "function"
    }
]

LOCK_ABI = [
    {
        "inputs": [
            {"internalType": "uint256", "name": "_value", "type": "uint256"},
            {"internalType": "uint256", "name": "_lockDuration", "type": "uint256"}
        ],
        "name": "createLock",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    }
]

TOKEN_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function"
    },
    {
        "constant": False,
        "inputs": [
            {"name": "spender", "type": "address"},
            {"name": "amount", "type": "uint256"}
        ],
        "name": "approve",
        "outputs": [{"name": "", "type": "bool"}],
        "type": "function"
    }
]

LOCK_DURATION = 62899200  # 2 года

class SonusProtocol:
    def __init__(self, wallet):
        self.wallet = wallet
        self.web3 = wallet.web3
        self.address = wallet.address
        self.private_key = wallet.private_key
        self.db = WalletDatabase()

        self.router = self.web3.eth.contract(
            address=Web3.to_checksum_address(contracts.SONUS_ROUTER_CONTRACT),
            abi=SWAP_ABI
        )
        self.lock_contract = self.web3.eth.contract(
            address=Web3.to_checksum_address(contracts.SONUS_LOCK_CONTRACT),
            abi=LOCK_ABI
        )
        self.sonus_token = self.web3.eth.contract(
            address=Web3.to_checksum_address(contracts.SONUS),
            abi=TOKEN_ABI
        )

    def log(self, message):
        print(message)
        logging.info(f"{self.address} | {message}")

    def random_eth_amount(self):
        percent = random.randint(*SONUS_TO_SWAP)
        balance_eth = self.wallet.get_balance_eth()
        amount = round(balance_eth * percent / 100, 6)
        return min(amount, balance_eth)

    def build_and_send_swap(self, eth_amount, to_token):
        gas_limit = random.randint(350000, 450000)
        amountOutMin = 0
        path = [contracts.WETH, to_token]
        deadline = int(time.time()) + 600

        tx = self.router.functions.swapExactETHForTokens(
            amountOutMin, path, self.address, deadline
        ).build_transaction({
            "from": self.address,
            "value": self.web3.to_wei(eth_amount, 'ether'),
            'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
            "gas": gas_limit,
            "gasPrice": self.web3.eth.gas_price,
            "chainId": self.web3.eth.chain_id
        })

        signed_tx = self.web3.eth.account.sign_transaction(tx, self.private_key)
        tx_hash = self.web3.eth.send_raw_transaction(signed_tx.rawTransaction)

        # Определение названия токена по адресу
        token_name = None
        for name, addr in contracts.__dict__.items():
            if isinstance(addr, str) and addr.lower() == to_token.lower():
                token_name = name
                break
        token_name = token_name or to_token

        self.log(f"[SWAP] {eth_amount} ETH → {token_name} | Tx: {tx_hash.hex()}")
        time.sleep(random.uniform(3, 6))
        time.sleep(random.uniform(3, 6))

    def reverse_swap(self, from_token):
        gas_limit = random.randint(350000, 450000)
        path = [from_token, contracts.WETH]
        to = self.address
        deadline = int(time.time()) + 600
        amountOutMin = 0

        if from_token == contracts.WETH:
            eth_amount = self.random_eth_amount()
            self.log(f"[REVERSE SWAP] ETH используется напрямую: {eth_amount} ETH")
            return

        token_contract = self.web3.eth.contract(
            address=Web3.to_checksum_address(from_token),
            abi=TOKEN_ABI
        )
        token_balance = token_contract.functions.balanceOf(self.address).call()

        if token_balance == 0:
            self.log(f"[REVERSE SWAP] Баланс {from_token} = 0, пропуск")
            return

        percent = random.randint(*SONUS_ALT_TO_SWAP)
        amount = int(token_balance * percent / 100)

        if amount == 0:
            self.log(f"[REVERSE SWAP] Расчётный amount = 0, пропуск")
            return

        approve_tx = token_contract.functions.approve(
            self.router.address,
            amount
        ).build_transaction({
            "from": self.address,
            'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
            "gas": gas_limit,
            "gasPrice": self.web3.eth.gas_price,
            "chainId": self.web3.eth.chain_id
        })
        signed = self.web3.eth.account.sign_transaction(approve_tx, self.private_key)
        self.web3.eth.send_raw_transaction(signed.rawTransaction)
        self.log(f"[REVERSE SWAP] Approve {from_token} отправлен")
        time.sleep(10)

        tx = self.router.functions.swapExactTokensForETH(
            amount, amountOutMin, path, to, deadline
        ).build_transaction({
            "from": self.address,
            'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
            "gas": 300_000,
            "gasPrice": self.web3.eth.gas_price,
            "chainId": self.web3.eth.chain_id
        })

        signed = self.web3.eth.account.sign_transaction(tx, self.private_key)
        tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)
        self.log(f"[REVERSE SWAP] {from_token} → ETH | Tx: {tx_hash.hex()}")
        time.sleep(random.uniform(3, 7))

    def make_swap(self):
        eth_amount = self.random_eth_amount()
        to_token = random.choice(SWAP_TARGET_TOKENS)
        self.build_and_send_swap(eth_amount, to_token)
        time.sleep(random.uniform(3, 7))

    def make_swap_to_usdc(self):
        USDC_TO_RECEIVE = [12, 15]
        eth_amount = self.random_eth_amount()
        to_token = random.choice(SWAP_TARGET_TOKENS)
        self.build_and_send_swap(eth_amount, to_token)
        time.sleep(random.uniform(3, 7))

    def lock_tokens(self, lock_count):
        gas_limit = random.randint(600000, 800000)
        sonus_balance = self.sonus_token.functions.balanceOf(self.address).call()
        sonus_balance_eth = self.web3.from_wei(sonus_balance, 'ether')
        self.log(f"[LOCK] Баланс SONUS перед локом: {sonus_balance_eth}")

        if sonus_balance_eth < 10:
            eth_amount = round(random.uniform(0.0001, 0.0002), 6)
            self.log(f"[LOCK] Баланс < 10 SONUS. Выполняем предварительный свап на {eth_amount} ETH")
            self.build_and_send_swap(eth_amount, contracts.SONUS)
            time.sleep(5)
            sonus_balance = self.sonus_token.functions.balanceOf(self.address).call()
            sonus_balance_eth = self.web3.from_wei(sonus_balance, 'ether')
            self.log(f"[LOCK] Новый баланс SONUS после свапа: {sonus_balance_eth}")

        if sonus_balance == 0:
            self.log("[LOCK] Баланс SONUS = 0, пропуск")
            return

        part_amount = sonus_balance // lock_count
        if part_amount == 0:
            self.log("[LOCK] Слишком маленький SONUS для деления")
            return

        approve_tx = self.sonus_token.functions.approve(
            self.lock_contract.address,
            sonus_balance
        ).build_transaction({
            "from": self.address,
            "nonce": self.web3.eth.get_transaction_count(self.address),
            "gas": gas_limit,
            "gasPrice": self.web3.eth.gas_price,
            "chainId": self.web3.eth.chain_id
        })
        signed = self.web3.eth.account.sign_transaction(approve_tx, self.private_key)
        self.web3.eth.send_raw_transaction(signed.rawTransaction)
        self.log("[LOCK] Approve отправлен")
        time.sleep(10)

        for i in range(lock_count):
            self.log(f"[LOCK] Лок {i+1}/{lock_count} на {self.web3.from_wei(part_amount, 'ether')} SONUS")
            lock_tx = self.lock_contract.functions.createLock(
                part_amount, 62899200
            ).build_transaction({
                "from": self.address,
                'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
                "gas": gas_limit,
                "gasPrice": self.web3.eth.gas_price,
                "chainId": self.web3.eth.chain_id
            })
            signed = self.web3.eth.account.sign_transaction(lock_tx, self.private_key)
            self.web3.eth.send_raw_transaction(signed.rawTransaction)
            delay = random.randint(*ACTIONS_TIMER)
            self.log(f"[TIMER] Ожидание {delay} сек до следующего лока")
            time.sleep(delay)


    def run(self):
        swap_count = random.randint(10, 14)
        lock_count = random.randint(5, 7)

        if self.db.is_protocol_completed(self.private_key, "Sonus"): # Проверяем не выполнен ли уже протокол для кошелька
            self.log(f"[SKIP] Sonus уже выполнен для {self.wallet.address}, пропуск")
        else:
            self.log(f"[SONUS] Свапы: {swap_count}, Локи: {lock_count}")

            for _ in range(swap_count):
                self.make_swap()
                delay = random.randint(*ACTIONS_TIMER)
                self.log(f"[TIMER] Ожидание {delay} сек до следующего действия")
                time.sleep(delay)

            self.reverse_swap(contracts.SONUS)
            delay = random.randint(*ACTIONS_TIMER)
            self.log(f"[TIMER] Ожидание {delay} сек до следующего действия")
            time.sleep(delay)
        
        if self.db.is_protocol_completed(self.private_key, "SonusLock"): # Проверяем не выполнен ли уже протокол для кошелька
            self.log(f"[SKIP] Sonus Lock уже выполнен для {self.wallet.address}, пропуск")
        else:
            self.lock_tokens(lock_count)
            delay = random.randint(*ACTIONS_TIMER)
            self.log(f"[TIMER] Ожидание {delay} сек до следующего действия")
            time.sleep(delay)
            self.db.mark_protocol_complete(self.private_key, "SonusLock")

        

