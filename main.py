import time
import random
import logging
import os
import importlib
from wallet_manager import Wallet
from config import SONEIUM_RPC, WALLETS_TIMER
from protocols.sonus import SonusProtocol
from protocols.wavex import WaveXProtocol
from database.wallet_database import WalletDatabase
from protocols.sonefi import SoneFiProtocol
from utils.check_wallet_balances import check_wallet_balances

# Настройка логирования
logging.basicConfig(filename='main.log', level=logging.INFO, format='%(asctime)s - %(message)s')

def log(message):
    print(message)
    logging.info(message)
    

def main():
    PROTOCOLS_DIR = "protocols"
    AVAILABLE_PROTOCOLS = []

    # Сканируем папку protocols и добавляем все модули, кроме __init__.py
    for filename in os.listdir(PROTOCOLS_DIR):
        if filename.endswith(".py") and filename != "__init__.py":
            module_name = filename[:-3]  # без .py
            full_module_path = f"{PROTOCOLS_DIR}.{module_name}"
            module = importlib.import_module(full_module_path)

            # По соглашению, класс должен иметь то же имя, что и файл, но с заглавной буквы
            # Например: sonus.py → SonusProtocol, wavex.py → WaveXProtocol
            class_candidates = [attr for attr in dir(module) if attr.endswith("Protocol")]
            if class_candidates:
                cls = getattr(module, class_candidates[0])  # первый найденный Protocol-класс
                AVAILABLE_PROTOCOLS.append(cls)


    # Инициализация базы данных
    db = WalletDatabase()

    # Первая инициализация из файлов privatekeys.txt и proxies.txt
    try:
        existing_wallets = [row[1] for row in db.get_wallets()]  # column: privatekey

        with open("data/privatekeys.txt") as pk_file:
            private_keys = [line.strip() for line in pk_file if line.strip()]

        try:
            with open("data/proxies.txt") as prx_file:
                proxies = [line.strip() for line in prx_file if line.strip()]
        except FileNotFoundError:
            proxies = [None] * len(private_keys)

        while len(proxies) < len(private_keys):
            proxies.append(None)

        for key, proxy in zip(private_keys, proxies):
            if key not in existing_wallets:
                db.insert_wallet(privatekey=key, proxy=proxy)
    except Exception as e:
        log(f"[ERROR] Ошибка при инициализации БД: {e}")

    wallets = []
    for row in db.get_wallets():
        privatekey = row[1]
        wallet = Wallet(privatekey, SONEIUM_RPC)
        wallets.append(wallet)


    check_wallet_balances(wallets)

    # 🛑 Ждём подтверждение запуска
    input("\nНажмите Enter, чтобы продолжить выполнение протоколов...")


    for i, wallet in enumerate(wallets):
        log(f"\n=== Старт работы с кошельком {wallet.address} ===")

        # Перемешиваем порядок выполнения протоколов
        random.shuffle(AVAILABLE_PROTOCOLS)


        for ProtocolClass in AVAILABLE_PROTOCOLS:
            try:
                protocol_instance = ProtocolClass(wallet)
                protocol_instance.run()
            except Exception as e:
                log(f"[ERROR] Ошибка при работе с {wallet.address}: {e}")

        # Задержка между кошельками
        if i < len(wallets) - 1:
            delay = random.randint(*WALLETS_TIMER)
            log(f"[TIMER] Пауза между кошельками: {delay} сек")
            time.sleep(delay)

if __name__ == "__main__":
    main()
