import requests
import os
import json
from datetime import datetime

# Configuración
POLYMARKET_API_URL = os.getenv('POLYMARKET_API_URL', 'https://gamma-api.polymarket.com/markets')

class PolymarketBot:

    def get_active_markets(self, limit=30):
        params = {
            "closed": "false",
            "limit": limit
        }

        try:
            r = requests.get(POLYMARKET_API_URL, params=params, timeout=20)
            r.raise_for_status()
            data = r.json()
            # Asegúrate de que siempre devuelves una lista
            return data if isinstance(data, list) else []
        except requests.RequestException as e:
            print(f"Error obteniendo mercados: {e}")
            return []

    def analyze_arbitrage_opportunities(self, markets):
        opportunities = []

        for m in markets:
            # Convertir strings JSON a listas
            try:
                prices_json = m.get("outcomePrices", "[]")
                outcomes_json = m.get("outcomes", "[]")
                
                prices = json.loads(prices_json)
                outcomes = json.loads(outcomes_json)
            except (json.JSONDecodeError, TypeError) as e:
                print(f"Error parseando JSON en mercado {m.get('id')}: {e}")
                continue

            # Solo mercados binarios
            if not prices or len(prices) != 2:
                continue

            try:
                p1 = float(prices[0])
                p2 = float(prices[1])
            except ValueError:
                continue

            price_sum = p1 + p2
            deviation = price_sum - 1.0

            if abs(deviation) > 0.01:
                print(f"Deviation: {deviation}")
                print(f"id: {m.get("id", "")}")
                opportunities.append({
                    "id": m["id"],
                    "question": m["question"],
                    "yes_price": p1,
                    "no_price": p2,
                    "sum": price_sum,
                    "deviation_pct": deviation * 100,
                    "volume": float(m.get("volume", 0)),
                    "liquidity": float(m.get("liquidity", 0)),
                    "signal": "BUY BOTH" if price_sum < 1 else "SELL BOTH"
                })

        return opportunities

    def format_market_display(self, markets):
        print(f"\nMercados activos – {datetime.now()}")
        print("-" * 80)

        for m in markets[:10]:
            # Convertir strings JSON a listas
            try:
                prices_json = m.get("outcomePrices", "[]")
                outcomes_json = m.get("outcomes", "[]")
                
                prices = json.loads(prices_json)
                outcomes = json.loads(outcomes_json)
            except (json.JSONDecodeError, TypeError) as e:
                print(f"Error parseando JSON en mercado {m.get('id')}: {e}")
                continue
            
            if not prices or len(prices) != 2:
                continue

            p1, p2 = map(float, prices)
            s = p1 + p2

            print(m["question"][:70])
            print(f"  Yes: {p1:.3f} | No: {p2:.3f} | Sum: {s:.3f} {'OK' if abs(s-1)<0.01 else '⚠'}")
            print(f"  Vol: ${float(m.get('volume',0)):,.0f}  Liq: ${float(m.get('liquidity',0)):,.0f}")
            print()

def main():
    bot = PolymarketBot()

    markets = bot.get_active_markets(limit=20)
    bot.format_market_display(markets)

    opps = bot.analyze_arbitrage_opportunities(markets)

    print("\nOportunidades detectadas")
    print("=" * 80)

    for o in sorted(opps, key=lambda x: abs(x["deviation_pct"]), reverse=True):
        print(o["question"][:60])
        print(f"  Sum: {o['sum']:.3f} | Dev: {o['deviation_pct']:.2f}% | {o['signal']}")
        print()

if __name__ == "__main__":
    main()
