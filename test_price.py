from app.tools.infrastructure_tools import fetch_price_feed

print("Testing Real Price Feed...")
result = fetch_price_feed({"asset": "QUBIC"})
print(f"QUBIC: {result}")

result = fetch_price_feed({"asset": "BTC"})
print(f"BTC: {result}")

result = fetch_price_feed({"asset": "ETH"})
print(f"ETH: {result}")
