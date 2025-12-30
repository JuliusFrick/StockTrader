"""
Main Trading Bot Application

This module integrates all components to create a complete algorithmic trading bot
that uses Order Imbalance strategy with real-time data from Binance.
"""

import time
import json
from datetime import datetime
from typing import Dict, Any

from ingestion.binance_websocket import BinanceWebSocket
from trading.order_imbalance import OrderImbalanceCalculator
from trading.trading_strategy import TradingStrategy
from trading.order_management import OrderManagementSystem
from trading.paper_trader import PaperTrader


class TradingBot:
    """
    Complete algorithmic trading bot using Order Imbalance strategy.
    
    Attributes:
        config (dict): Bot configuration
        websocket_client (BinanceWebSocket): WebSocket client for data
        trading_strategy (TradingStrategy): Trading strategy
        oms (OrderManagementSystem): Order Management System
        running (bool): Bot running status
        start_time (datetime): Bot start time
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Trading Bot.
        
        Args:
            config: Bot configuration dictionary
        """
        self.config = config
        self.websocket_client = None
        self.trading_strategy = None
        self.oms = None
        self.running = False
        self.start_time = None
    
    def initialize(self):
        """Initialize all bot components."""
        print("Initializing Trading Bot...")
        
        # Initialize trading strategy
        self.trading_strategy = TradingStrategy(
            initial_balance=self.config.get('initial_balance', 10000),
            trading_pair=self.config.get('trading_pair', 'BTC/USDT'),
            regression_window=self.config.get('regression_window', 20),
            oi_threshold=self.config.get('oi_threshold', 0.1),
            trade_amount=self.config.get('trade_amount', 0.01)
        )
        
        # Initialize Order Management System
        self.oms = OrderManagementSystem(
            trading_strategy=self.trading_strategy,
            max_drawdown=self.config.get('max_drawdown', 0.1),
            max_trade_size=self.config.get('max_trade_size', 0.05),
            max_position_size=self.config.get('max_position_size', 0.2)
        )
        
        print("✓ Trading Strategy initialized")
        print("✓ Order Management System initialized")
    
    def _on_message(self, data: Dict[str, Any]):
        """
        Handle incoming WebSocket messages.
        
        Args:
            data: Incoming order book data
        """
        try:
            # Process the order book update
            result = self.oms.process_order_book_update(data)
            
            # Print key information
            current_time = datetime.now().strftime('%H:%M:%S')
            action = result['action']
            oi = result['order_imbalance']
            price = result['current_price']
            portfolio_value = result['portfolio_status']['portfolio_value']
            pnl = result['portfolio_status']['pnl']
            position = result['portfolio_status']['position']
            
            # Only print significant events
            if action != 'no_action':
                print(f"[{current_time}] {action.upper()}: OI={oi:.4f}, Price=${price:,.2f}, "
                      f"Portfolio=${portfolio_value:,.2f}, P&L=${pnl:,.2f}, Position={position}")
            
            # Check for emergency conditions
            oms_status = result['oms_status']
            if not oms_status['risk_limits_ok']:
                print(f"[{current_time}] ⚠️  RISK LIMIT VIOLATION: {oms_status}")
                if oms_status['emergency_stop']:
                    self.stop()
                    
        except Exception as e:
            print(f"Error processing message: {e}")
    
    def start(self):
        """Start the trading bot."""
        if self.running:
            print("Bot is already running")
            return
            
        print("Starting Trading Bot...")
        self.running = True
        self.start_time = datetime.now()
        
        # Connect to Binance WebSocket
        symbol = self.config.get('trading_pair', 'btcusdt').lower().replace('/', '')
        self.websocket_client = BinanceWebSocket(symbol=symbol, on_message=self._on_message)
        self.websocket_client.connect()
        
        print(f"✓ Connected to Binance WebSocket for {symbol.upper()}")
        print(f"✓ Bot started at {self.start_time}")
        print(f"✓ Initial balance: ${self.config.get('initial_balance', 10000):,.2f}")
        print("✓ Trading bot is now running...")
        print("Press Ctrl+C to stop the bot.")
    
    def stop(self):
        """Stop the trading bot."""
        if not self.running:
            print("Bot is not running")
            return
            
        print("Stopping Trading Bot...")
        self.running = False
        
        # Disconnect WebSocket
        if self.websocket_client:
            self.websocket_client.disconnect()
            
        # Calculate final performance
        end_time = datetime.now()
        runtime = end_time - self.start_time
        
        final_status = self.trading_strategy.get_strategy_performance()
        portfolio_status = self.paper_trader.get_portfolio_status(
            self.trading_strategy.price_history[-1] if self.trading_strategy.price_history else 50000
        )
        
        print(f"✓ Bot stopped at {end_time}")
        print(f"✓ Runtime: {runtime}")
        print(f"✓ Final portfolio value: ${portfolio_status['portfolio_value']:,.2f}")
        print(f"✓ Total P&L: ${portfolio_status['pnl']:,.2f} ({portfolio_status['pnl_percent']:.2f}%)")
        print(f"✓ Total trades executed: {final_status['total_trades']}")
        
        # Print trade history summary
        trade_history = self.paper_trader.get_trade_history()
        if not trade_history.empty:
            print("\nTrade History Summary:")
            print(trade_history[['timestamp', 'type', 'price', 'amount', 'order_imbalance']].tail(10))
        
        print("\n✓ Trading bot stopped successfully")
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get current bot status.
        
        Returns:
            dict: Current bot status
        """
        if not self.running:
            return {'status': 'stopped'}
            
        current_price = self.trading_strategy.price_history[-1] if self.trading_strategy.price_history else 50000
        
        return {
            'status': 'running',
            'start_time': self.start_time,
            'runtime': str(datetime.now() - self.start_time),
            'current_price': current_price,
            'portfolio_status': self.paper_trader.get_portfolio_status(current_price),
            'oms_status': self.oms.get_oms_status(),
            'strategy_performance': self.trading_strategy.get_strategy_performance()
        }


def load_config() -> Dict[str, Any]:
    """
    Load bot configuration from environment variables.
    
    Returns:
        dict: Bot configuration
    """
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    return {
        'trading_pair': os.getenv('TRADING_PAIR', 'BTC/USDT'),
        'initial_balance': float(os.getenv('INITIAL_BALANCE', '10000')),
        'max_drawdown': float(os.getenv('MAX_DRAWDOWN', '0.1')),
        'regression_window': int(os.getenv('REGRESSION_WINDOW', '20')),
        'oi_threshold': float(os.getenv('OI_THRESHOLD', '0.1')),
        'trade_amount': float(os.getenv('TRADE_AMOUNT', '0.01')),
        'max_trade_size': float(os.getenv('MAX_TRADE_SIZE', '0.05')),
        'max_position_size': float(os.getenv('MAX_POSITION_SIZE', '0.2'))
    }


def main():
    """Main function to run the trading bot."""
    print("Stock Trader - Algorithmic Trading Bot")
    print("=" * 50)
    print("Order Imbalance Strategy with Linear Regression")
    print()
    
    # Load configuration
    config = load_config()
    print("Configuration:")
    for key, value in config.items():
        print(f"  {key}: {value}")
    print()
    
    # Initialize and start bot
    bot = TradingBot(config)
    bot.initialize()
    
    try:
        bot.start()
        
        # Keep bot running
        while bot.running:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\nReceived keyboard interrupt...")
        bot.stop()
    except Exception as e:
        print(f"Bot error: {e}")
        bot.stop()


if __name__ == "__main__":
    main()