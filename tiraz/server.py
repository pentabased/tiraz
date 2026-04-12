"""
tiraz WebTransport server

accepts shuttle wheel connections, receives bend datagrams,
feeds them to the loom, and streams display updates back

uses pywebtransport (asyncio-based WebTransport over QUIC/HTTP3)
"""

import logging

from pywebtransport import (
    ServerApp,
    ServerConfig,
    WebTransportSession,
)
from pywebtransport.events import EventType

from tiraz.bend import BendKind, CantKind, LoopKind
from tiraz.loom import Loom
from tiraz.plaza import Plaza
from tiraz.wire import decode_bend, serialize_display

_logger = logging.getLogger(__name__)

DEFAULT_HOST = "localhost"
DEFAULT_PORT = 4433
DEFAULT_DISPLAY_WIDTH = 80
DEFAULT_DISPLAY_HEIGHT = 24


async def handle_wheel(
    session: WebTransportSession,
    *,
    plaza: Plaza,
    display_width: int = DEFAULT_DISPLAY_WIDTH,
    display_height: int = DEFAULT_DISPLAY_HEIGHT,
) -> None:
    """handle a single shuttle wheel session

    receives bend datagrams, feeds them to a loom instance, and sends
    display updates back over a unidirectional stream
    """
    author = f"wheel-{session.session_id}"
    loom = Loom(
        plaza=plaza,
        author=author,
        display_width=display_width,
        display_height=display_height,
    )

    _logger.info("wheel %s connected", author)

    # send initial display
    display = loom._render()
    send_stream = await session.create_unidirectional_stream()
    display_data = serialize_display(display)
    await send_stream.write(
        data=len(display_data).to_bytes(4, "big") + display_data
    )

    # listen for datagrams (bends)
    while not session.is_closed:
        try:
            event = await session.events.wait_for(
                event_type=[
                    EventType.DATAGRAM_RECEIVED,
                    EventType.SESSION_CLOSED,
                ],
                timeout=3600.0,  # 1 hour — no idle disconnect
            )
        except Exception:
            break

        if event.type == EventType.SESSION_CLOSED:
            break

        if event.type != EventType.DATAGRAM_RECEIVED:
            continue

        data = event.data
        if not isinstance(data, dict):
            continue
        datagram = data.get("data")
        if not isinstance(datagram, (bytes, bytearray)):
            continue

        try:
            bend = decode_bend(bytes(datagram))
        except ValueError as e:
            _logger.warning("invalid bend datagram: %s", e)
            continue

        # handle quit
        if bend.kind == BendKind.CANT and bend.glyph == CantKind.QUIT:
            _logger.info("wheel %s quit", author)
            await loom.submit_verse()
            break

        # handle submit (loop-verse submits the current verse)
        if bend.kind == BendKind.LOOP and bend.glyph == LoopKind.VERSE:
            await loom.submit_verse()
            display = loom._render()
        else:
            display = await loom.push(bend)

        # send updated display
        display_data = serialize_display(display)
        try:
            await send_stream.write(
                data=len(display_data).to_bytes(4, "big") + display_data
            )
        except Exception as e:
            _logger.warning("failed to send display: %s", e)
            break

    _logger.info("wheel %s disconnected", author)


def create_app(
    *,
    plaza: Plaza | None = None,
    certfile: str = "certs/cert.pem",
    keyfile: str = "certs/key.pem",
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    display_width: int = DEFAULT_DISPLAY_WIDTH,
    display_height: int = DEFAULT_DISPLAY_HEIGHT,
) -> tuple[ServerApp, Plaza]:
    """create a tiraz server app

    returns (app, plaza) so the caller can inspect the plaza after
    running
    """
    if plaza is None:
        plaza = Plaza()

    config = ServerConfig(
        certfile=certfile,
        keyfile=keyfile,
        bind_host=host,
        bind_port=port,
    )

    app = ServerApp(config=config)
    _plaza = plaza
    _width = display_width
    _height = display_height

    @app.route(path="/wheel")
    async def wheel_route(session: WebTransportSession) -> None:
        await handle_wheel(
            session,
            plaza=_plaza,
            display_width=_width,
            display_height=_height,
        )

    return app, plaza


def run_server(
    *,
    certfile: str = "certs/cert.pem",
    keyfile: str = "certs/key.pem",
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
) -> None:
    """run the tiraz server (blocking)"""
    app, _plaza = create_app(
        certfile=certfile,
        keyfile=keyfile,
        host=host,
        port=port,
    )
    _logger.info("tiraz listening on %s:%d", host, port)
    app.run(host=host, port=port)
