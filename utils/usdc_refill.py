from utils import contracts
from protocols.sonefi import SoneFiProtocol
from protocols.sonus import SonusProtocol
from web3 import Web3
import time
import random
from config import ACTIONS_TIMER

TOKEN_ABI = [
    {
        "name": "balanceOf",
        "type": "function",
        "stateMutability": "view",
        "inputs": [{"name": "_owner", "type": "address"}],
        "outputs": [{"name": "", "type": "uint256"}]
    },
    {
        "name": "approve",
        "type": "function",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "spender", "type": "address"},
            {"name": "amount", "type": "uint256"}
        ],
        "outputs": [{"name": "", "type": "bool"}]
    }
]


def usdc_refill(wallet):
    address = wallet.address
    web3 = wallet.web3
    print(f"💼 {address} | USDC Refill for PERPDEX")

    token_contract = web3.eth.contract(address=Web3.to_checksum_address(contracts.USDC), abi=TOKEN_ABI)
    raw_balance = token_contract.functions.balanceOf(address).call()
    current_usdc = raw_balance / 1e6
    print(f"💼 {address} | Current USDC Balance: {current_usdc:.2f}")

    if current_usdc >= 13:
        print(f"💼 {address} | Баланс USDC >= 13 → Refill не требуется")
        return

    # 🔥 Рассчитываем недостающую сумму в USDC (чтобы получилось 13–14)
    target_usdc = random.uniform(13, 14)
    usdc_to_add = target_usdc - current_usdc
    print(f"💼 {address} | Нужно дозаполнить ≈ {usdc_to_add:.2f} USDC")

    # Получаем цену ETH из SoneFi
    sonefi = SoneFiProtocol(wallet)
    eth_price = sonefi.get_eth_price_from_pyth()

    # Цена ETH приходит в формате "умноженная на 1e8", так что приводим к нормальному виду
    eth_price_normal = eth_price / 1e8

    if eth_price is None:
        print(f"[ERROR] Не удалось получить цену ETH, refill отменён")
        return
    else: 
        print(f"[ETH PRICE: {eth_price_normal} $")


    # 💰 Рассчитываем необходимое количество ETH
    eth_to_swap = (usdc_to_add / eth_price_normal) * random.uniform(1.05, 1.1)  # с запасом
    eth_to_swap_wei = int(eth_to_swap * 1e18)

    print(f"💼 {address} | Свапаем ≈ {eth_to_swap:.6f} ETH")

    # Вызываем свап ETH → USDC через Sonus
    try:
        sonus = SonusProtocol(wallet)
        sonus.build_and_send_swap(eth_to_swap, contracts.USDC)
        delay = random.randint(30,40)
        print(f"[TIMER] Пауза {delay} сек после refill")
        time.sleep(delay)
    except Exception as e:
        print(f"[ERROR] Ошибка при свапе ETH → USDC: {str(e)}")
