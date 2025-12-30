"""
Binance WebSocket Data Ingestion Layer

This module provides real-time Level 2 order book data from Binance
using WebSocket connections.
"""

import json
import threading
import time
from typing import Callable, Dict, Any
import websocket
from dotenv import load_dotenv
import os

load_dotenv()

class BinanceWebSocket:
    """
    Binance WebSocket client for streaming Level 2 order book data.
    
    Attributes:
        symbol (str): Trading pair symbol (e.g., 'btcusdt')
        ws_url (str): Binance WebSocket URL
        on_message (Callable): Callback function for incoming messages
        ws (websocket.WebSocketApp): WebSocket connection
        stop_event (threading.Event): Event to signal connection stop
    """
    
    def __init__(self, symbol: str = "btcusdt", on_message: Callable = None):
        """
        Initialize Binance WebSocket client.
        
        Args:
            symbol: Trading pair symbol in lowercase (default: 'btcusdt')
            on_message: Callback function to handle incoming messages
        """
        self.symbol = symbol.lower()
        self.ws_url = f"wss://stream.binance.com:9443/ws/{self.symbol}@depth@100ms"
        self.on_message = on_message
        self.ws = None
        self.stop_event = threading.Event()
        
    def _on_message(self, ws: websocket.WebSocketApp, message: str):
        """
        Handle incoming WebSocket messages.
        
        Args:
            ws: WebSocket connection
            message: Incoming message as JSON string
        """
        try:
            data = json.loads(message)
            if self.on_message:
                self.on_message(data)
        except json.JSONDecodeError as e:
            print(f"Error decoding message: {e}")
        except Exception as e:
            print(f"Error processing message: {e}")
    
    def _on_error(self, ws: websocket.WebSocketApp, error: Exception):
        """
        Handle WebSocket errors.
        
        Args:
            ws: WebSocket connection
            error: Error exception
        """
        print(f"WebSocket error: {error}")
    
    def _on_close(self, ws: websocket.WebSocketApp, close_status_code: int, close_msg: str):
        """
        Handle WebSocket connection close.
        
        Args:
            ws: WebSocket connection
            close_status_code: Close status code
            close_msg: Close message
        """
        print(f"WebSocket closed: {close_status_code} - {close_msg}")
    
    def _on_open(self, ws: websocket.WebSocketApp):
        """
        Handle WebSocket connection open.
        
        Args:
            ws: WebSocket connection
        """
        print(f"WebSocket connected to {self.ws_url}")
    
    def connect(self):
        """
        Establish WebSocket connection to Binance.
        """
        self.ws = websocket.WebSocketApp(
            self.ws_url,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close
        )
        
        # Start WebSocket in a separate thread
        ws_thread = threading.Thread(target=self.ws.run_forever)
        ws_thread.daemon = True
        ws_thread.start()
        
        return self.ws
    
    def disconnect(self):
        """
        Disconnect WebSocket connection.
        """
        if self.ws:
            self.ws.close()
            self.stop_event.set()
    
    def is_connected(self) -> bool:
        """
        Check if WebSocket is connected.
        
        Returns:
            bool: True if connected, False otherwise
        """
        return self.ws and self.ws.sock and self.ws.sock.connected


def test_connection():
    """
    Test Binance WebSocket connection.
    """
    def message_handler(data: Dict[str, Any]):
        """Simple message handler for testing."""
        print(f"Received data: {data}")
        
    # Create and connect WebSocket
    ws_client = BinanceWebSocket(on_message=message_handler)
    ws_client.connect()
    
    # Keep connection alive for testing
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        ws_client.disconnect()


if __name__ == "__main__":
    test_connection()