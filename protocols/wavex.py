import time
import random
import logging
import requests
from web3 import Web3
from config import ACTIONS_TIMER, FUTURES_TIMER
from decimal import Decimal, getcontext
from utils import contracts
from database.wallet_database import WalletDatabase
from utils.usdc_refill import usdc_refill

# Настройка логирования
logging.basicConfig(filename='wavex_protocol.log', level=logging.INFO, format='%(asctime)s - %(message)s')


WAVEX_ABI = [
    {
        "inputs": [
            {"internalType": "address[]", "name": "_path", "type": "address[]"},
            {"internalType": "address", "name": "_indexToken", "type": "address"},
            {"internalType": "uint256", "name": "_amountIn", "type": "uint256"},
            {"internalType": "uint256", "name": "_minOut", "type": "uint256"},
            {"internalType": "uint256", "name": "_sizeDelta", "type": "uint256"},
            {"internalType": "bool", "name": "_isLong", "type": "bool"},
            {"internalType": "uint256", "name": "_acceptablePrice", "type": "uint256"},
            {"internalType": "uint256", "name": "_executionFee", "type": "uint256"},
            {"internalType": "bytes32", "name": "_referralCode", "type": "bytes32"},
            {"internalType": "address", "name": "_callbackTarget", "type": "address"}
        ],
        "name": "createIncreasePosition",
        "outputs": [],
        "stateMutability": "payable",
        "type": "function"
    },
    {
    "inputs": [
        {"internalType": "address[]", "name": "_path", "type": "address[]"},
        {"internalType": "address", "name": "_indexToken", "type": "address"},
        {"internalType": "uint256", "name": "_collateralDelta", "type": "uint256"},
        {"internalType": "uint256", "name": "_sizeDelta", "type": "uint256"},
        {"internalType": "bool", "name": "_isLong", "type": "bool"},
        {"internalType": "address", "name": "_receiver", "type": "address"},
        {"internalType": "uint256", "name": "_acceptablePrice", "type": "uint256"},
        {"internalType": "uint256", "name": "_minOut", "type": "uint256"},
        {"internalType": "uint256", "name": "_executionFee", "type": "uint256"},
        {"internalType": "bool", "name": "_withdrawETH", "type": "bool"},
        {"internalType": "address", "name": "_callbackTarget", "type": "address"}
    ],
    "name": "createDecreasePosition",
    "outputs": [],
    "stateMutability": "payable",
    "type": "function"
    }

]

PLUGIN_APPROVAL_ABI = [
    {
        "inputs": [{"internalType": "address", "name": "_plugin", "type": "address"}],
        "name": "approvePlugin",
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

class WaveXProtocol:
    def __init__(self, wallet):
        self.wallet = wallet
        self.web3 = wallet.web3
        self.address = wallet.address
        self.private_key = wallet.private_key
        self.last_size_delta = 0
        self.ifPositionOpened = False
        self.db = WalletDatabase()

        self.position_router = self.web3.eth.contract(
            address=Web3.to_checksum_address(contracts.WAVEX_ROUTER),
            abi=WAVEX_ABI
        )

        self.usdc_token = self.web3.eth.contract(
            address=Web3.to_checksum_address(contracts.USDC),
            abi=TOKEN_ABI
        )

    def log(self, msg):
        print(msg)
        logging.info(f"{self.address} | {msg}")

    def approve_usdc(self):
        gas_limit = random.randint(350000, 450000)
        try:
            max_approve = int(2**256 - 1)
            gas_price = int(self.web3.eth.gas_price * 1.3)  # +30% от текущей цены газа

            # Заменили адрес на WAVEX_ROUTER_MAIN
            tx = self.usdc_token.functions.approve(
                Web3.to_checksum_address(contracts.WAVEX_ROUTER_MAIN), max_approve
            ).build_transaction({
                'from': self.address,
                'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
                'gas': gas_limit,
                'gasPrice': gas_price,
                'chainId': self.web3.eth.chain_id
            })

            signed = self.web3.eth.account.sign_transaction(tx, self.private_key)
            tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)
            self.log(f"[APPROVE] USDC MAX_APPROVE {max_approve} → WAVEX_ROUTER_MAIN | Tx: {tx_hash.hex()}")

            receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            if receipt.status == 1:
                self.log("[APPROVE] Approve успешно подтверждён")
            else:
                self.log("[APPROVE] Approve отклонён!")

            time.sleep(3)

        except Exception as e:
            self.log(f"[ERROR] Approve USDC failed: {str(e)}")




    def approve_plugin(self):
        gas_limit = random.randint(350000, 450000)
        router_contract = self.web3.eth.contract(
            address=Web3.to_checksum_address(contracts.WAVEX_ROUTER_MAIN),  # твой Router
            abi=PLUGIN_APPROVAL_ABI
        )
        plugin_address = Web3.to_checksum_address(contracts.WAVEX_PLUGIN)
    
        tx = router_contract.functions.approvePlugin(plugin_address).build_transaction({
            'from': self.address,
            'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
            'gas': gas_limit,
            'gasPrice': self.web3.eth.gas_price,
            'chainId': self.web3.eth.chain_id
        })
        signed = self.web3.eth.account.sign_transaction(tx, self.private_key)
        tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)
        self.log(f"[WAVEX] ApprovePlugin отправлен | Tx: {tx_hash.hex()}")
        time.sleep(5)


    def get_astr_price_from_pyth(self):
        price_id = "89b814de1eb2afd3d3b498d296fca3a873e644bafb587e84d181a01edd682853"
        url = f"https://hermes.pyth.network/api/latest_price_feeds?ids[]={price_id}"

        try:
            response = requests.get(url)
            if response.status_code != 200:
                print(f"[ERROR] HTTP {response.status_code}: {response.text}")
                return None

            data = response.json()
            price = Decimal(data[0]["price"]["price"])
            expo = int(data[0]["price"]["expo"])

            real_price = price * (Decimal(10) ** Decimal(abs(expo)))
            return int(real_price)
        except Exception as e:
            print(f"[EXCEPTION] Ошибка получения цены: {e}")
            return None

    # Пример генерации amount_in (11-13 USDC в формате wei)
    def generate_amount_in(self):
        usdc_decimals = 6  # для USDC
        amount = random.uniform(11, 13)
        return int(amount * (10 ** usdc_decimals))

    # Генерация значения плеча (leverage) из списка допустимых вариантов
    def generate_leverage(self):
        return random.choice([1.1, 1.2, 1.3, 1.4, 1.5])
        
    # Генерация size_delta с учётом amount_in и рандомного плеча
    def generate_size_delta(self, amount_in):
        leverage = self.generate_leverage()
        size_delta = int(amount_in * leverage * 1e24)
        return size_delta, leverage

    def create_increase_position(self):
        gas_limit = random.randint(600000, 800000)
        usdc_balance = self.usdc_token.functions.balanceOf(self.address).call()
        usdc_balance_units = usdc_balance / 1e6
        realPrice = self.get_astr_price_from_pyth()

        if usdc_balance_units<13:
            usdc_refill(self.wallet)

        if usdc_balance_units>13: 
            path = [contracts.USDC, contracts.ASTR]  # пример, уточни токены
            amount_in = self.generate_amount_in()
            size_delta, leverage = self.generate_size_delta(amount_in)
            self.log(f"[DETAILS] amount_in: {amount_in / 1e6:.2f} USDC | leverage: {leverage}x")
            min_out = 0
            is_long = True
            acceptable_price = int(realPrice * Decimal(1e30))
            if acceptable_price is None:
                self.ifPositionOpened = False
            execution_fee = int(self.web3.to_wei(0.00002, 'ether'))
            referral_code = bytes.fromhex('00' * 32)
            callback_target = self.address
            
            self.last_size_delta = size_delta # сохраняем дельту лонга

            tx = self.position_router.functions.createIncreasePosition(
                path,
                contracts.ASTR,
                amount_in,
                min_out,
                int(size_delta),
                is_long,
                int(acceptable_price),
                execution_fee,
                referral_code,
                callback_target
            ).build_transaction({
                'from': self.address,
                'value': execution_fee,
                'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
                'gas': gas_limit,
                'gasPrice': self.web3.eth.gas_price,
                'chainId': self.web3.eth.chain_id
            })

            signed = self.web3.eth.account.sign_transaction(tx, self.private_key)
            tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)
            receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            if receipt.status == 1:
                self.log(f"[WAVEX] Increase Position | Tx: {tx_hash.hex()}")
                self.ifPositionOpened = True
            else:
                self.log("[WAVEX] Increase Position | Остановка выполнения.")
                self.ifPositionOpened = False
        else:
                self.log("[WAVEX] Increase Position | USDC Balance is less than 13.")
                self.ifPositionOpened = False

    def create_decrease_position(self, size_delta):
        gas_limit = random.randint(350000, 450000)
        path = [contracts.ASTR, contracts.USDC]  # обратный путь
        index_token = contracts.ASTR
        collateral_delta = 0  # как в тестовой транзакции
        is_long = True
        receiver = self.address

        acceptable_price = self.get_astr_price_from_pyth()
        if acceptable_price is None:
            self.log("[ERROR] Не удалось получить цену для закрытия позиции")
            return

        # Уменьшим acceptable_price на 10% для успешного закрытия позиции
        acceptable_price = int(Decimal(acceptable_price) * Decimal("0.9"))

        min_out = 0
        execution_fee = int(self.web3.to_wei(0.00002, 'ether'))
        withdraw_eth = False
        callback_target = self.address

        tx = self.position_router.functions.createDecreasePosition(
            path,
            index_token,
            collateral_delta,
            size_delta,
            is_long,
            receiver,
            acceptable_price,
            min_out,
            execution_fee,
            withdraw_eth,
            callback_target
        ).build_transaction({
            'from': self.address,
            'value': execution_fee,
            'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
            'gas': gas_limit,
            'gasPrice': self.web3.eth.gas_price,
            'chainId': self.web3.eth.chain_id
        })

        signed = self.web3.eth.account.sign_transaction(tx, self.private_key)
        tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)
        receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

        self.log(f"[WAVEX] Decrease Position | Tx: {tx_hash.hex()}")
        self.ifPositionOpened = False


    def run(self):
        if self.db.is_protocol_completed(self.private_key, "WaveX"): # Проверяем не выполнен ли уже протокол для кошелька
            self.log(f"[SKIP] WaveX уже выполнен для {self.wallet.address}, пропуск")
        else:
            self.approve_plugin() #Approve для будущего использования протокола
            time.sleep(random.randint(*ACTIONS_TIMER))

            tx_count = random.randint(5, 7)

            self.log(f"[RUN] Начинаем {tx_count} транзакций")
            self.approve_usdc() #Unlimited approve USDC

            for i in range(tx_count):
                # --- Увеличиваем позицию ---
                self.create_increase_position()
                delay = random.randint(*FUTURES_TIMER)
                self.log(f"[TIMER] Пауза {delay} сек перед закрытием позиции")
                time.sleep(delay)

                if self.ifPositionOpened:
                    self.create_decrease_position(self.last_size_delta)
                    self.log(f"[LAST DELTA] Last Delta: {self.last_size_delta}")
                    delay = random.randint(*FUTURES_TIMER)
                    self.log(f"[TIMER] Пауза {delay} сек после закрытия позиции")
                    time.sleep(delay)
                else:
                    self.log("[SKIP] Позиция не была открыта — закрытие пропущено")
            
            self.db.mark_protocol_complete(self.private_key, "WaveX")

