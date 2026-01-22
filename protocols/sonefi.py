import time
import random
import logging
import requests
from decimal import Decimal
from web3 import Web3
from utils import contracts
from config import SONEFI_TO_SWAP, SWAP_TARGET_TOKENS, ACTIONS_TIMER, SONEFI_ALT_TO_SWAP
from database.wallet_database import WalletDatabase

SONEFI_AGGREGATOR_ABI = [
    {
        "inputs": [
            {
                "components": [
                    {"internalType": "uint16", "name": "routeType", "type": "uint16"},
                    {"internalType": "address", "name": "pool", "type": "address"},
                    {"internalType": "address", "name": "tokenIn", "type": "address"},
                    {"internalType": "uint256", "name": "amountIn", "type": "uint256"},
                    {"internalType": "uint256", "name": "minAmountOut", "type": "uint256"},
                    {"internalType": "bytes", "name": "extra", "type": "bytes"}
                ],
                "internalType": "struct Route[]",
                "name": "routes",
                "type": "tuple[]"
            },
            {"internalType": "address", "name": "tokenOut", "type": "address"},
            {"internalType": "uint256", "name": "amountOutMin", "type": "uint256"},
            {"internalType": "uint256", "name": "amountOutExpected", "type": "uint256"},
            {"internalType": "address", "name": "to", "type": "address"},
            {"internalType": "uint256", "name": "deadline", "type": "uint256"}
        ],
        "name": "swapExactETHForTokens",
        "outputs": [],
        "stateMutability": "payable",
        "type": "function"
    },
    {
        "inputs": [
            {
                "components": [
                    {"internalType": "uint16", "name": "routeType", "type": "uint16"},
                    {"internalType": "address", "name": "pool", "type": "address"},
                    {"internalType": "address", "name": "tokenIn", "type": "address"},
                    {"internalType": "uint256", "name": "amountIn", "type": "uint256"},
                    {"internalType": "uint256", "name": "minAmountOut", "type": "uint256"},
                    {"internalType": "bytes", "name": "extra", "type": "bytes"}
                ],
                "internalType": "struct Route[]",
                "name": "routes",
                "type": "tuple[]"
            },
            {"internalType": "address", "name": "tokenIn", "type": "address"},
            {"internalType": "uint256", "name": "amountOutMin", "type": "uint256"},
            {"internalType": "uint256", "name": "amountOutExpected", "type": "uint256"},
            {"internalType": "address", "name": "to", "type": "address"},
            {"internalType": "uint256", "name": "deadline", "type": "uint256"}
        ],
        "name": "swapExactTokensForETH",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    }
]

TOKEN_ABI = [
    {
        "constant": False,
        "inputs": [
            {"name": "spender", "type": "address"},
            {"name": "amount", "type": "uint256"}
        ],
        "name": "approve",
        "outputs": [{"name": "", "type": "bool"}],
        "type": "function"
    },
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function"
    }
]

class SoneFiProtocol:
    def __init__(self, wallet):
        self.wallet = wallet
        self.web3 = wallet.web3
        self.address = wallet.address
        self.private_key = wallet.private_key
        self.sonefi_contract = self.web3.eth.contract(
            address=Web3.to_checksum_address(contracts.SONEFI_AGGREGATOR),
            abi=SONEFI_AGGREGATOR_ABI
        )
        self.increase_contract = self.web3.eth.contract(
            address=Web3.to_checksum_address(contracts.SONEFI_INCREASE_CONTRACT),
            abi=SONEFI_AGGREGATOR_ABI
        )

        self.db = WalletDatabase()


        self.ETH_USDC_ROUTE = {
            contracts.USDC: [
                (
                    5,
                    Web3.to_checksum_address(contracts.WETH),
                    Web3.to_checksum_address(contracts.USDC),
                    0,
                    0,
                    bytes.fromhex(
                        "0000000000000000000000000000000000000000000000000000000000000064"
                        "0000000000000000000000000000000000000000000000000000000000000000"
                    )
                )
            ],
        }

    def log(self, msg):
        print(msg)
        logging.info(f"{self.address} | {msg}")

    def approve_token(self, token_address):
        gas_limit = random.randint(350000, 450000)
        token = self.web3.eth.contract(address=Web3.to_checksum_address(token_address), abi=TOKEN_ABI)
        amount = int(2 ** 256 - 1)
        tx = token.functions.approve(contracts.SONEFI_AGGREGATOR, amount).build_transaction({
            'from': self.address,
            'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
            'gas': gas_limit,
            'gasPrice': int(self.web3.eth.gas_price * 1.3),
            'chainId': self.web3.eth.chain_id
        })
        signed = self.web3.eth.account.sign_transaction(tx, self.private_key)
        tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)
        self.log(f"[APPROVE] Approve for token {token_address} | Tx: {tx_hash.hex()}")
        self.web3.eth.wait_for_transaction_receipt(tx_hash)

    def swap_exact_eth_for_tokens(self):
        gas_limit = random.randint(350000, 450000)
        eth_balance = self.web3.eth.get_balance(self.address)
        if eth_balance == 0:
            self.log("[SKIP] Баланс ETH = 0")
            return

        token_out = contracts.USDC
        percent = random.randint(*SONEFI_TO_SWAP)
        eth_to_swap = int(eth_balance * percent / 100)

        if eth_to_swap == 0:
            self.log("[SKIP] ETH для свапа = 0")
            return

        amountOutMin = 0
        amountOutExpected = int(eth_to_swap * 0.98)
        deadline = int(time.time()) + 900

        route = (
            5,
            Web3.to_checksum_address(contracts.WETH),
            Web3.to_checksum_address(contracts.USDC),
            eth_to_swap,
            0,
            bytes.fromhex(
                "0000000000000000000000000000000000000000000000000000000000000064"
                "0000000000000000000000000000000000000000000000000000000000000000"
            )
        )

        try:
            tx = self.sonefi_contract.functions.swapExactETHForTokens(
                [route],
                token_out,
                amountOutMin,
                amountOutExpected,
                self.address,
                deadline
            ).build_transaction({
                'from': self.address,
                'value': eth_to_swap,
                'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
                'gas': gas_limit,
                'gasPrice': self.web3.eth.gas_price,
                'chainId': self.web3.eth.chain_id
            })

            signed = self.web3.eth.account.sign_transaction(tx, self.private_key)
            tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)

            self.log(f"[SONEFI] Swap ETH → Token {str(token_out)} | {eth_to_swap / 1e18:.6f} ETH | Tx: {tx_hash.hex()}")

        except Exception as e:
            self.log(f"[ERROR] Swap ETH → Token {token_out} | Ошибка: {str(e)}")


    def swap_exact_tokens_for_eth(self):
        gas_limit = random.randint(350000, 450000)
        token_in = contracts.USDC
        token = self.web3.eth.contract(address=Web3.to_checksum_address(token_in), abi=TOKEN_ABI)
        amount_usdc = token.functions.balanceOf(self.address).call()

        if amount_usdc == 0:
            self.log("[SKIP] Баланс токена USDC для обратного свапа = 0")
            return

        self.approve_token(token_in)

        percent = random.randint(*SONEFI_ALT_TO_SWAP)
        amount_in = int(amount_usdc * percent / 100)

        amount_out_min = 0
        amount_out_expected = int(amount_in * random.uniform(0.95, 1.05))  # просто для оценки
        deadline = int(time.time()) + 900

        route = (
            5,
            Web3.to_checksum_address(contracts.USDC),  # <-- проверь, чтобы был корректный pool-адрес
            Web3.to_checksum_address(contracts.WETH),
            amount_in,
            amount_out_min,
            bytes.fromhex(
                "00000000000000000000000000000000000000000000000000000000000001f4"
                "0000000000000000000000000000000000000000000000000000000000000000"
            )
        )

        try:
            tx = self.sonefi_contract.functions.swapExactTokensForETH(
                [route],
                token_in,
                amount_out_min,
                amount_out_expected,
                self.address,
                deadline
            ).build_transaction({
                'from': self.address,
                'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
                'gas': gas_limit,
                'gasPrice': self.web3.eth.gas_price,
                'chainId': self.web3.eth.chain_id
            })

            signed = self.web3.eth.account.sign_transaction(tx, self.private_key)
            tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)
            self.log(f"[SONEFI] Swap USDC → ETH | {amount_in / 1e6:.6f} USDC | Tx: {tx_hash.hex()}")

        except Exception as e:
            self.log(f"[ERROR] Обратный свап USDC → ETH | Ошибка: {str(e)}")

    def get_eth_price_from_pyth(self):
        url = "https://hermes.pyth.network/v2/updates/price/latest"
        params = {
            "parsed": "true",
            "ids[]": "ff61491a931112ddf1bd8147cd1b641375f79f5825126d665480874634fd0ace"
        }

        try:
            response = requests.get(url, params=params)
            if response.status_code != 200:
                self.log(f"[ERROR] HTTP {response.status_code}: {response.text}")
                return None

            data = response.json()
            price = Decimal(data["parsed"][0]["price"]["price"])
            expo = int(data["parsed"][0]["price"]["expo"])
            real_price = price * (Decimal(10) ** expo)  # это и есть 1883.64
            acceptable_price = int(real_price * Decimal("1e8"))  # ✅ теперь всё типизировано правильно

            self.log(f"[PYTH] Real ETH price: {real_price:.6f} | acceptablePrice: {acceptable_price}")
            return acceptable_price

        except Exception as e:
            self.log(f"[EXCEPTION] Ошибка получения цены из PYTH: {e}")
            return None

    # def create_increase_position_raw(self, amount_usdc, size_delta):
    #     acceptable_price = self.get_eth_price_from_pyth()
    #     if acceptable_price is None:
    #         self.log("[ERROR] Не удалось получить acceptablePrice")
    #         return

    #     execution_fee = self.web3.to_wei("0.0001", "ether")
    #     referral_code = b'\x00' * 32
    #     callback_target = '0x0000000000000000000000000000000000000000'
    #     method_selector = '0xee6eed9f'

    #     # Параметры вызова createIncreasePosition внутри execute(data)
    #     calldata_inner = self.web3.codec.encode_abi(
    #         [
    #             'address[]',       # path
    #             'address',         # indexToken
    #             'uint256',         # amountIn
    #             'uint256',         # minOut
    #             'uint256',         # sizeDelta
    #             'bool',            # isLong
    #             'uint256',         # acceptablePrice
    #             'uint256',         # executionFee
    #             'bytes32',         # referralCode
    #             'address'          # callbackTarget
    #         ],
    #         [
    #             [contracts.USDC, contracts.WETH],
    #             contracts.WETH,
    #             amount_usdc,
    #             0,
    #             size_delta,
    #             True,
    #             acceptable_price,
    #             execution_fee,
    #             referral_code,
    #             callback_target
    #         ]
    #     )

    #     # Полный calldata: метод селектор + закодированные аргументы
    #     full_inner_call = method_selector + self.web3.to_hex(calldata_inner)[2:]

    #     # Упаковываем inner_call в массив (bytes[])
    #     calldata_outer = self.web3.codec.encode_abi(
    #         ['bytes[]'],
    #         [[bytes.fromhex(full_inner_call[2:])]]
    #     )

    #     try:
    #         tx = self.increase_contract.functions.execute(calldata_outer).build_transaction({
    #             'from': self.address,
    #             'value': execution_fee,
    #             'nonce': self.web3.eth.get_transaction_count(self.address, 'pending'),
    #             'gas': random.randint(400_000, 500_000),
    #             'gasPrice': int(self.web3.eth.gas_price * random.uniform(1.1, 1.3)),
    #             'chainId': self.web3.eth.chain_id
    #         })
    #         signed = self.web3.eth.account.sign_transaction(tx, self.private_key)
    #         tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)
    #         self.log(f"[SONEFI] OPEN POSITION via execute(data) | Tx: {tx_hash.hex()}")
    #     except Exception as e:
    #         self.log(f"[ERROR] execute(data) call | Ошибка: {str(e)}")




    def run(self):
        swap_times = random.randint(10, 14)

        if self.db.is_protocol_completed(self.private_key, "SoneFI"): # Проверяем не выполнен ли уже протокол для кошелька
            self.log(f"[SKIP] SoneFI уже выполнен для {self.wallet.address}, пропуск")
        else:
            self.log(f"[SONEFI] Начинаем {swap_times} свапов ETH → USDC и обратно")

            for i in range(swap_times):
                try:
                    self.swap_exact_eth_for_tokens()
                    delay = random.randint(*ACTIONS_TIMER)
                    self.log(f"[TIMER] Пауза {delay} сек перед обратным свапом")
                    time.sleep(delay)
                    #self.swap_exact_tokens_for_eth()
                    #delay = random.randint(*ACTIONS_TIMER)
                    #self.log(f"[TIMER] Пауза {delay} сек перед следующим свапом")
                    #time.sleep(delay)
                except Exception as e:
                    self.log(f"[ERROR] Ошибка при свапе #{i+1}: {str(e)}")
            self.db.mark_protocol_complete(self.private_key, "SoneFI")
        
        #amount_usdc = int(11 * 1e6)  # 10 USDC
        #size_delta = int(amount_usdc * 1.1)  # 1.1x плечо
        #self.create_increase_position_raw(amount_usdc, size_delta)

