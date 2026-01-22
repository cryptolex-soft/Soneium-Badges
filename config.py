from utils import contracts

# RPC-ссылка для сети Soneium
SONEIUM_RPC = "https://rpc.soneium.org"  # Пример, замени на актуальную

ACTIONS_TIMER = [10, 20] # задержка между транзакциями
WALLETS_TIMER = [60, 90] # задержка между кошельками
FUTURES_TIMER = [50, 70] # задержка между перп декс позициями

SWAP_TARGET_TOKENS = [contracts.SONUS, contracts.USDC, contracts.ASTR]

SONUS_TO_SWAP = [1, 2] # какой % баланса ETH свапать за транзакцию в протоколе Sonus
SONUS_ALT_TO_SWAP = [60, 80] # какой % баланса токенов свапать за транзакцию в протоколе Sonus


SONEFI_TO_SWAP = [1, 2]
SONEFI_ALT_TO_SWAP = [60, 80]