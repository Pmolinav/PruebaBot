import asyncio
import time
import aiohttp
import json
import websockets
from datetime import datetime, timedelta
from dataclasses import dataclass

@dataclass
class Config:
    entry_price: float = 0.45
    exit_price: float = 0.55
    market_id: str = "46355009611748812828498711248657299613829092506826016960351684734388479793864"
    
@dataclass
class MarketState:
    best_bid: float | None = None
    best_ask: float | None = None
    last_price: float | None = None

class MarketMakingStrategy:

    def __init__(self, config: Config):
        self.config = config
        self.position_open = True
        self.position_side = "BUY"  # or "SELL"

    def on_price_update(self, state: MarketState):
        if not self.position_open:
            self._check_entry(state)
        else:
            self._check_exit(state)

    def _check_entry(self, state: MarketState):
        print(
            f"[CHECK ENTRY] "
            f"best_ask={state.best_ask} | "
            f"entry_target={self.config.entry_price}"
        )

        if state.best_ask is None:
            return

        if state.best_ask <= self.config.entry_price:
            print(f"[ENTRY SIGNAL] Would place LIMIT BUY at {state.best_ask}")
            self.position_open = True


    def _check_exit(self, state: MarketState):
        print(
            f"[CHECK EXIT] "
            f"best_bid={state.best_bid} | "
            f"exit_target={self.config.exit_price}"
        )

        if state.best_bid is None:
            return

        if state.best_bid >= self.config.exit_price:
            print(f"[EXIT SIGNAL] Would CASH OUT at {state.best_bid}")
            self.position_open = False


class PolymarketWSClient:

    def __init__(self, strategy: MarketMakingStrategy, state: MarketState):
        self.strategy = strategy
        self.state = state

    async def connect(self):
        uri = "wss://ws-subscriptions-clob.polymarket.com/ws/market"
        async with websockets.connect(uri) as ws:
            await self._subscribe(ws)
            async for message in ws:
                self._handle_message(json.loads(message))

    async def _subscribe(self, ws):
        payload = {
            "type": "market",
            "assets_ids": ["46355009611748812828498711248657299613829092506826016960351684734388479793864"]
        }
        await ws.send(json.dumps(payload))

    def _handle_message(self, payload):
        # Polymarket puede enviar:
        # - un dict (single event)
        # - una list (batch de eventos)

        if isinstance(payload, list):
            for msg in payload:
                self._handle_single_message(msg)
        elif isinstance(payload, dict):
            self._handle_single_message(payload)
        else:
            print(f"[UNKNOWN PAYLOAD TYPE] {type(payload)}")

    def _handle_single_message(self, msg):
        print("\n[WS RAW MESSAGE]")
        print(json.dumps(msg, indent=2))

        msg_type = msg.get("event_type")
        print(f"[WS TYPE] {msg_type}")

        if msg_type == "price_change":
            self._check_price_change(msg)

        print(
            f"[STATE] "
            f"position_open={self.strategy.position_open}"
        )

    def _check_price_change(self, msg):
        for change in msg.get("price_changes", []):
            price = float(change["price"])
            size = float(change["size"])
            side = change["side"]
            asset_id = change["asset_id"]
            
            # Tu lógica:
            if not self.position_open and side == "BUY" and price <= self.config.entry_price:
                print(f"[ENTRY SIGNAL] BUY {asset_id} at {price} size {size}")
                self.position_open = True

            if self.position_open and side == "SELL" and price >= self.config.exit_price:
                print(f"[EXIT SIGNAL] CASH OUT {asset_id} at {price} size {size}")
                self.position_open = False
        self.strategy.on_price_update(self.state)

def round_up_to_next_15min(dt: datetime) -> datetime:
    """
    Redondea hacia arriba al siguiente múltiplo de 15 minutos.
    Ej: 12:07 -> 12:15, 12:16 -> 12:30, 12:59 -> 13:00
    """
    # minutos actuales
    minutes = dt.minute
    # cuántos minutos añadir para llegar al siguiente múltiplo de 15
    add_minutes = 15 - (minutes % 15)
    if add_minutes == 15 and dt.second == 0 and dt.microsecond == 0:
        add_minutes = 0  # ya estamos exactos en múltiplo de 15
    # nuevo datetime
    new_dt = dt + timedelta(minutes=add_minutes)
    # segundos y microsegundos a 0
    new_dt = new_dt.replace(second=0, microsecond=0)
    return new_dt

async def fetch_market_id():
    # ahora + 10 minutos
    now = datetime.utcnow() + timedelta(minutes=10)
    target_dt = round_up_to_next_15min(now)

    # timestamp en segundos
    target_timestamp = int(target_dt.timestamp())

    slug = f"btc-updown-15m-{target_timestamp}"
    print(f"[SLUG] Buscando mercado con slug: {slug}")

    url = f"https://gamma-api.polymarket.com/markets/slug/{slug}"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise Exception(f"Error al llamar API: {resp.status}")
            data = await resp.json()

    clob_token_ids = data.get("clobTokenIds", [])
    if not clob_token_ids:
        raise Exception("No se encontraron clobTokenIds en el mercado")

    market_id = clob_token_ids[0]  # primer valor
    print(f"[MARKET ID] market_id fijado: {market_id}")

    return slug, market_id
    
async def main():
    slug, market_id = await fetch_market_id()
    
    config = Config(
        entry_price=0.45,
        exit_price=0.55,
        market_id=market_id
    )
    state = MarketState()
    strategy = MarketMakingStrategy(config)
    client = PolymarketWSClient(strategy, state)

    print(f"[CONFIG] market_id en config: {config.market_id}")
    
    # Aquí conectaría al WebSocket
    # await client.connect()

asyncio.run(main())

