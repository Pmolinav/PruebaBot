import requests
import os
import json
import random
from datetime import datetime

# Configuración
POLYMARKET_API_URL = os.getenv('POLYMARKET_API_URL', 'https://gamma-api.polymarket.com/markets')

class PolymarketBot:
    
    def get_active_markets(self, limit=100, offset=0):
        """
        Obtiene mercados activos con paginación
        
        Args:
            limit: número de mercados por página (máx 50)
            offset: número de mercados a saltar
        """
        params = {
            "closed": "false",
            "limit": limit,
            "offset": offset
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
    
    def get_multiple_pages(self, pages=1, per_page=50):
        """
        Obtiene múltiples páginas de mercados
        
        Args:
            pages: número de páginas a obtener
            per_page: mercados por página (máx 50)
        
        Returns:
            Lista combinada de todos los mercados
        """
        all_markets = []
        
        for page in range(pages):
            offset = page * per_page
            print(f"Obteniendo página {page + 1}/{pages} (offset: {offset})...")
            
            markets = self.get_active_markets(limit=per_page, offset=offset)
            
            if not markets:
                print(f"No hay más mercados disponibles en la página {page + 1}")
                break
            
            all_markets.extend(markets)
            print(f"  ✓ Obtenidos {len(markets)} mercados (total acumulado: {len(all_markets)})")
            
            # Pequeña pausa para no sobrecargar la API
            if page < pages - 1 and markets:
                import time
                time.sleep(0.5)
        
        return all_markets

    # Los métodos analyze_arbitrage_opportunities y format_market_display 
    # se mantienen igual que antes...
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
                print(f"id: {m.get('id', '')}")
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

    def format_market_display(self, markets, sample_size=10):
        print(f"\nEJemplo de mercados activos – {datetime.now()}")
        print("-" * 80)
        print()

        # Tomar una muestra aleatoria
        if len(markets) > sample_size:
            sample_markets = random.sample(markets, sample_size)
        else:
            sample_markets = markets

        for m in sample_markets:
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
    
    # Configuración de paginación
    print("=" * 60)
    print("POLYMARKET BOT - DETECTOR DE ARBITRAJE")
    print("=" * 60)
    
    # Preguntar cuántas páginas buscar
    try:
        pages = int(input("\n¿Cuántas páginas quieres buscar? (100 mercados por página): "))
        if pages <= 0:
            print("Debes introducir un número positivo. Usando 1 página por defecto.")
            pages = 1
    except ValueError:
        print("Entrada no válida. Usando 1 página por defecto.")
        pages = 1
    
    print(f"\n🔍 Buscando en {pages} página(s) (máx {pages * 50} mercados)...")
    
    # Obtener todos los mercados de múltiples páginas
    all_markets = bot.get_multiple_pages(pages=pages, per_page=50)
    
    if not all_markets:
        print("❌ No se pudieron obtener mercados. Verifica tu conexión.")
        return
    
    print(f"\n✅ Total obtenido: {len(all_markets)} mercados activos")
    
    # Mostrar algunos mercados (primeros 10)
    bot.format_market_display(all_markets)
    
    # Analizar oportunidades de arbitraje
    print("\n🔍 Analizando oportunidades de arbitraje...")
    opps = bot.analyze_arbitrage_opportunities(all_markets)
    
    # Mostrar resultados
    print("\n" + "=" * 80)
    print("RESULTADOS DEL ANÁLISIS")
    print("=" * 80)
    
    if opps:
        print(f"🎯 Se encontraron {len(opps)} oportunidades de arbitraje (>1% desviación):")
        print("-" * 80)
        
        # Ordenar por desviación porcentual
        for i, o in enumerate(sorted(opps, key=lambda x: abs(x["deviation_pct"]), reverse=True), 1):
            print(f"\n{i}. {o['question'][:60]}...")
            print(f"   ID: {o['id']}")
            print(f"   Precios: Yes={o['yes_price']:.4f}, No={o['no_price']:.4f}")
            print(f"   Suma: {o['sum']:.4f} (Desviación: {o['deviation_pct']:.2f}%)")
            print(f"   Señal: {o['signal']}")
            print(f"   Volumen: ${o['volume']:,.2f} | Liquidez: ${o['liquidity']:,.2f}")
    else:
        print("❌ No se encontraron oportunidades de arbitraje significativas (>1% desviación)")
        
        # Mostrar estadísticas de los mercados analizados
        binary_markets = sum(1 for m in all_markets 
                           if m.get("outcomePrices") and 
                           len(json.loads(m.get("outcomePrices", "[]"))) == 2)
        
        print(f"\n📊 Estadísticas:")
        print(f"   - Mercados totales obtenidos: {len(all_markets)}")
        print(f"   - Mercados binarios (Sí/No): {binary_markets}")
        print(f"   - Mercados con otros formatos: {len(all_markets) - binary_markets}")
        
        # Mostrar la mayor y menor suma de precios encontrada
        sums = []
        for m in all_markets:
            try:
                prices_json = m.get("outcomePrices", "[]")
                prices = json.loads(prices_json)
                if len(prices) == 2:
                    p1, p2 = map(float, prices)
                    sums.append(p1 + p2)
            except:
                continue
        
        if sums:
            print(f"   - Suma mínima encontrada: {min(sums):.4f}")
            print(f"   - Suma máxima encontrada: {max(sums):.4f}")
            print(f"   - Suma promedio: {sum(sums)/len(sums):.4f}")

if __name__ == "__main__":
    main()