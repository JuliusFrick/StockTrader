"""
Paper Trader Module

This module implements a paper trading simulation that allows testing
trading strategies without using real money. It tracks portfolio balance,
executes virtual trades, and calculates P&L.
"""

from typing import Dict, Any, Optional
from datetime import datetime
import pandas as pd
from dotenv import load_dotenv
import os

load_dotenv()


class PaperTrader:
    """
    Paper trading simulation for testing trading strategies.
    
    Attributes:
        initial_balance (float): Starting balance in USD
        current_balance (float): Current USD balance
        asset_balance (float): Current asset balance
        trading_pair (str): Trading pair (e.g., 'BTC/USDT')
        trade_history (list): List of executed trades
        position (str): Current position ('long', 'short', 'neutral')
        max_drawdown (float): Maximum allowed drawdown percentage
        starting_balance (float): Balance at start of session
    """
    
    def __init__(self, initial_balance: float = None, trading_pair: str = None):
        """
        Initialize Paper Trader.
        
        Args:
            initial_balance: Starting balance in USD (default from .env)
            trading_pair: Trading pair (default from .env)
        """
        self.initial_balance = float(initial_balance) if initial_balance else float(os.getenv('INITIAL_BALANCE', '10000'))
        self.current_balance = self.initial_balance
        self.asset_balance = 0.0
        self.trading_pair = trading_pair or os.getenv('TRADING_PAIR', 'BTC/USDT')
        self.trade_history = []
        self.position = 'neutral'
        self.max_drawdown = float(os.getenv('MAX_DRAWDOWN', '0.1'))  # 10% default
        self.starting_balance = self.initial_balance
    
    def _calculate_portfolio_value(self, current_price: float) -> float:
        """
        Calculate total portfolio value in USD.
        
        Args:
            current_price: Current price of the asset
            
        Returns:
            float: Total portfolio value
        """
        return self.current_balance + (self.asset_balance * current_price)
    
    def _check_drawdown(self, current_price: float) -> bool:
        """
        Check if portfolio has exceeded maximum drawdown.
        
        Args:
            current_price: Current price of the asset
            
        Returns:
            bool: True if drawdown exceeded, False otherwise
        """
        portfolio_value = self._calculate_portfolio_value(current_price)
        drawdown = (self.starting_balance - portfolio_value) / self.starting_balance
        
        if drawdown >= self.max_drawdown:
            print(f"MAX DRAWDOWN EXCEEDED: {drawdown:.2%}")
            return True
        return False
    
    def execute_trade(self, trade_type: str, price: float, amount: float, 
                     order_imbalance: float, timestamp: Optional[datetime] = None) -> bool:
        """
        Execute a virtual trade.
        
        Args:
            trade_type: 'buy' or 'sell'
            price: Execution price
            amount: Amount to trade (in asset units for buy, asset units for sell)
            order_imbalance: Current order imbalance value
            timestamp: Trade timestamp (default: current time)
            
        Returns:
            bool: True if trade executed successfully, False otherwise
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        # Check drawdown before trading
        if self._check_drawdown(price):
            return False
            
        trade_success = False
        
        if trade_type.lower() == 'buy':
            # Buy: spend USD, receive asset
            cost = amount * price
            if cost <= self.current_balance:
                self.current_balance -= cost
                self.asset_balance += amount
                self.position = 'long'
                trade_success = True
                
                trade_record = {
                    'timestamp': timestamp,
                    'type': 'buy',
                    'price': price,
                    'amount': amount,
                    'cost': cost,
                    'order_imbalance': order_imbalance,
                    'usd_balance': self.current_balance,
                    'asset_balance': self.asset_balance
                }
                self.trade_history.append(trade_record)
            else:
                print(f"Insufficient funds for buy order: {cost} > {self.current_balance}")
                
        elif trade_type.lower() == 'sell':
            # Sell: spend asset, receive USD
            if amount <= self.asset_balance:
                proceeds = amount * price
                self.current_balance += proceeds
                self.asset_balance -= amount
                self.position = 'short' if self.asset_balance > 0 else 'neutral'
                trade_success = True
                
                trade_record = {
                    'timestamp': timestamp,
                    'type': 'sell',
                    'price': price,
                    'amount': amount,
                    'proceeds': proceeds,
                    'order_imbalance': order_imbalance,
                    'usd_balance': self.current_balance,
                    'asset_balance': self.asset_balance
                }
                self.trade_history.append(trade_record)
            else:
                print(f"Insufficient assets for sell order: {amount} > {self.asset_balance}")
        else:
            print(f"Invalid trade type: {trade_type}")
            
        return trade_success
    
    def close_position(self, price: float, timestamp: Optional[datetime] = None) -> bool:
        """
        Close current position by selling all assets.
        
        Args:
            price: Current price for closing
            timestamp: Trade timestamp (default: current time)
            
        Returns:
            bool: True if position closed successfully, False otherwise
        """
        if self.asset_balance > 0:
            return self.execute_trade('sell', price, self.asset_balance, 0, timestamp)
        return True
    
    def get_portfolio_status(self, current_price: float) -> Dict[str, Any]:
        """
        Get current portfolio status.
        
        Args:
            current_price: Current price of the asset
            
        Returns:
            dict: Portfolio status information
        """
        portfolio_value = self._calculate_portfolio_value(current_price)
        pnl = portfolio_value - self.initial_balance
        pnl_percent = (pnl / self.initial_balance) * 100
        
        return {
            'timestamp': datetime.now(),
            'usd_balance': self.current_balance,
            'asset_balance': self.asset_balance,
            'portfolio_value': portfolio_value,
            'pnl': pnl,
            'pnl_percent': pnl_percent,
            'position': self.position,
            'trades_executed': len(self.trade_history)
        }
    
    def get_trade_history(self) -> pd.DataFrame:
        """
        Get trade history as DataFrame.
        
        Returns:
            pd.DataFrame: Trade history
        """
        if not self.trade_history:
            return pd.DataFrame()
            
        return pd.DataFrame(self.trade_history)
    
    def reset(self):
        """Reset paper trader to initial state."""
        self.current_balance = self.initial_balance
        self.asset_balance = 0.0
        self.trade_history = []
        self.position = 'neutral'
        self.starting_balance = self.initial_balance


def test_paper_trader():
    """Test the Paper Trader module."""
    print("Testing Paper Trader:")
    print("=" * 50)
    
    # Initialize trader
    trader = PaperTrader(initial_balance=10000, trading_pair='BTC/USDT')
    
    # Test initial status
    status = trader.get_portfolio_status(current_price=50000)
    print(f"Initial Status: {status}")
    print()
    
    # Test buy order
    print("Executing buy order...")
    buy_success = trader.execute_trade('buy', price=50000, amount=0.1, order_imbalance=0.5)
    print(f"Buy successful: {buy_success}")
    
    status = trader.get_portfolio_status(current_price=50000)
    print(f"After Buy: {status}")
    print()
    
    # Test sell order
    print("Executing sell order...")
    sell_success = trader.execute_trade('sell', price=52000, amount=0.05, order_imbalance=-0.3)
    print(f"Sell successful: {sell_success}")
    
    status = trader.get_portfolio_status(current_price=52000)
    print(f"After Partial Sell: {status}")
    print()
    
    # Test close position
    print("Closing position...")
    close_success = trader.close_position(price=51000)
    print(f"Close successful: {close_success}")
    
    status = trader.get_portfolio_status(current_price=51000)
    print(f"After Close: {status}")
    print()
    
    # Show trade history
    print("Trade History:")
    trade_history = trader.get_trade_history()
    print(trade_history)
    
    # Test drawdown protection
    print("\nTesting drawdown protection...")
    trader.reset()
    
    # Force some losing trades
    for i in range(3):
        trader.execute_trade('buy', price=50000, amount=0.2, order_imbalance=0.1)
        trader.execute_trade('sell', price=45000, amount=0.2, order_imbalance=-0.1)
    
    status = trader.get_portfolio_status(current_price=45000)
    print(f"After losing trades: {status}")


if __name__ == "__main__":
    test_paper_trader()