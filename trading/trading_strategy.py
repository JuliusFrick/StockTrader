"""
Trading Strategy Module

This module implements the complete trading strategy using Order Imbalance
and Linear Regression for price prediction.
"""

import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from typing import Dict, Any, Optional
from datetime import datetime
from .order_imbalance import OrderImbalanceCalculator
from .paper_trader import PaperTrader


class TradingStrategy:
    """
    Implement the complete trading strategy using Order Imbalance and Linear Regression.
    
    Attributes:
        oi_calculator (OrderImbalanceCalculator): Order Imbalance calculator
        paper_trader (PaperTrader): Paper trading simulation
        regression_window (int): Window size for linear regression
        oi_threshold (float): Threshold for triggering trades
        trade_amount (float): Fixed trade amount in asset units
        price_history (list): History of prices for regression
        oi_history (list): History of OI values for regression
        regression_model (LinearRegression): Regression model
    """
    
    def __init__(self, initial_balance: float = 10000, trading_pair: str = 'BTC/USDT',
                 regression_window: int = 20, oi_threshold: float = 0.1, 
                 trade_amount: float = 0.01):
        """
        Initialize Trading Strategy.
        
        Args:
            initial_balance: Starting balance in USD
            trading_pair: Trading pair
            regression_window: Window size for linear regression
            oi_threshold: Threshold for triggering trades
            trade_amount: Fixed trade amount in asset units
        """
        self.oi_calculator = OrderImbalanceCalculator()
        self.paper_trader = PaperTrader(initial_balance, trading_pair)
        self.regression_window = regression_window
        self.oi_threshold = oi_threshold
        self.trade_amount = trade_amount
        self.price_history = []
        self.oi_history = []
        self.regression_model = LinearRegression()
    
    def _update_regression_data(self, price: float, oi: float):
        """
        Update price and OI history for regression.
        
        Args:
            price: Current price
            oi: Current order imbalance
        """
        self.price_history.append(price)
        self.oi_history.append(oi)
        
        # Keep only the most recent data points
        if len(self.price_history) > self.regression_window * 2:
            self.price_history = self.price_history[-self.regression_window * 2:]
            self.oi_history = self.oi_history[-self.regression_window * 2:]
    
    def _train_regression_model(self) -> bool:
        """
        Train linear regression model on recent data.
        
        Returns:
            bool: True if model trained successfully, False otherwise
        """
        if len(self.price_history) < self.regression_window * 2:
            return False
            
        try:
            # Prepare data for regression
            X = np.array(self.oi_history[-self.regression_window:]).reshape(-1, 1)
            y = np.array(self.price_history[-self.regression_window:])
            
            # Train model
            self.regression_model.fit(X, y)
            return True
            
        except Exception as e:
            print(f"Error training regression model: {e}")
            return False
    
    def _predict_price(self, current_oi: float) -> Optional[float]:
        """
        Predict price using linear regression.
        
        Args:
            current_oi: Current order imbalance
            
        Returns:
            float: Predicted price, or None if prediction fails
        """
        if not hasattr(self.regression_model, 'coef_'):
            return None
            
        try:
            predicted_price = self.regression_model.predict([[current_oi]])[0]
            return float(predicted_price)
            
        except Exception as e:
            print(f"Error predicting price: {e}")
            return None
    
    def _should_enter_long(self, oi: float) -> bool:
        """
        Determine if should enter long position.
        
        Args:
            oi: Current order imbalance
            
        Returns:
            bool: True if should enter long
        """
        return oi > self.oi_threshold and self.paper_trader.position != 'long'
    
    def _should_enter_short(self, oi: float) -> bool:
        """
        Determine if should enter short position.
        
        Args:
            oi: Current order imbalance
            
        Returns:
            bool: True if should enter short
        """
        return oi < -self.oi_threshold and self.paper_trader.position != 'short'
    
    def _should_exit_position(self, oi: float) -> bool:
        """
        Determine if should exit current position.
        
        Args:
            oi: Current order imbalance
            
        Returns:
            bool: True if should exit position
        """
        if self.paper_trader.position == 'long':
            return oi < -self.oi_threshold  # Exit long if OI turns negative
        elif self.paper_trader.position == 'short':
            return oi > self.oi_threshold  # Exit short if OI turns positive
        return False
    
    def process_order_book_update(self, order_book_data: Dict[str, Any], 
                                 timestamp: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Process order book update and execute trading logic.
        
        Args:
            order_book_data: Order book data
            timestamp: Timestamp of the update
            
        Returns:
            dict: Action taken and current status
        """
        if timestamp is None:
            timestamp = datetime.now()
            
        # Calculate Order Imbalance
        oi = self.oi_calculator.calculate_order_imbalance(order_book_data)
        
        # Get current price (best bid price)
        best_bid = order_book_data['bids'][0] if order_book_data['bids'] else None
        if not best_bid:
            return {'action': 'no_action', 'reason': 'no_bid_data'}
            
        current_price = float(best_bid[0])
        
        # Update regression data
        self._update_regression_data(current_price, oi)
        
        # Train regression model
        self._train_regression_model()
        
        # Get portfolio status
        portfolio_status = self.paper_trader.get_portfolio_status(current_price)
        
        # Check for trading signals
        action_taken = 'no_action'
        
        if self._should_exit_position(oi):
            # Exit current position
            if self.paper_trader.position == 'long':
                self.paper_trader.close_position(current_price, timestamp)
                action_taken = 'exit_long'
            elif self.paper_trader.position == 'short':
                # For short positions, we'd need to buy to cover
                # In our paper trader, this means buying back the asset
                self.paper_trader.execute_trade('buy', current_price, self.paper_trader.asset_balance, oi, timestamp)
                action_taken = 'exit_short'
                
        elif self._should_enter_long(oi):
            # Enter long position
            predicted_price = self._predict_price(oi)
            if predicted_price and predicted_price > current_price:
                success = self.paper_trader.execute_trade('buy', current_price, self.trade_amount, oi, timestamp)
                if success:
                    action_taken = 'enter_long'
                    
        elif self._should_enter_short(oi):
            # Enter short position (sell first, then buy back later)
            predicted_price = self._predict_price(oi)
            if predicted_price and predicted_price < current_price:
                # For short selling, we need to have the asset to sell
                # In paper trading, we'll simulate having the asset
                success = self.paper_trader.execute_trade('sell', current_price, self.trade_amount, oi, timestamp)
                if success:
                    action_taken = 'enter_short'
        
        # Get updated portfolio status
        updated_status = self.paper_trader.get_portfolio_status(current_price)
        
        return {
            'action': action_taken,
            'order_imbalance': oi,
            'current_price': current_price,
            'portfolio_status': updated_status,
            'timestamp': timestamp
        }
    
    def get_strategy_performance(self) -> Dict[str, Any]:
        """
        Get performance metrics for the trading strategy.
        
        Returns:
            dict: Performance metrics
        """
        trade_history = self.paper_trader.get_trade_history()
        
        if trade_history.empty:
            return {
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0.0,
                'total_pnl': 0.0,
                'sharpe_ratio': 0.0
            }
            
        # Calculate basic metrics
        total_trades = len(trade_history)
        
        # For simplicity, we'll calculate PNL based on trade pairs
        # This is a simplified calculation - real implementation would track each trade pair
        winning_trades = 0
        losing_trades = 0
        total_pnl = 0.0
        
        # Simple PNL calculation (this would be more sophisticated in production)
        final_status = self.paper_trader.get_portfolio_status(
            self.price_history[-1] if self.price_history else 50000
        )
        total_pnl = final_status['pnl']
        
        return {
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': winning_trades / total_trades if total_trades > 0 else 0.0,
            'total_pnl': total_pnl,
            'sharpe_ratio': 0.0  # Would require more data to calculate properly
        }
    
    def reset(self):
        """Reset the trading strategy."""
        self.oi_calculator.reset()
        self.paper_trader.reset()
        self.price_history = []
        self.oi_history = []


def test_trading_strategy():
    """Test the Trading Strategy."""
    print("Testing Trading Strategy:")
    print("=" * 60)
    
    # Initialize strategy
    strategy = TradingStrategy(
        initial_balance=10000,
        trading_pair='BTC/USDT',
        regression_window=10,
        oi_threshold=0.05,
        trade_amount=0.01
    )
    
    # Simulate order book updates
    test_data = [
        # Initial neutral state
        {'bids': [[50000.0, 1.0]], 'asks': [[50001.0, 1.5]]},
        {'bids': [[50000.5, 1.1]], 'asks': [[50001.2, 1.4]]},
        
        # Strong buying pressure - should trigger long
        {'bids': [[50001.0, 1.5]], 'asks': [[50001.5, 1.2]]},
        {'bids': [[50001.5, 2.0]], 'asks': [[50002.0, 1.1]]},
        {'bids': [[50002.0, 2.5]], 'asks': [[50002.5, 1.0]]},
        
        # Price increases (favorable for long position)
        {'bids': [[50003.0, 1.8]], 'asks': [[50003.5, 1.3]]},
        {'bids': [[50004.0, 1.6]], 'asks': [[50004.5, 1.4]]},
        
        # Reversal - strong selling pressure
        {'bids': [[50003.5, 1.2]], 'asks': [[50004.0, 1.8]]},
        {'bids': [[50003.0, 0.8]], 'asks': [[50003.5, 2.2]]},
        {'bids': [[50002.5, 0.5]], 'asks': [[50003.0, 2.5]]},
        
        # Price decreases (should trigger exit)
        {'bids': [[50002.0, 0.7]], 'asks': [[50002.5, 2.0]]},
    ]
    
    print("Processing order book updates...")
    print()
    
    for i, data in enumerate(test_data):
        result = strategy.process_order_book_update(data)
        
        if result['action'] != 'no_action':
            print(f"Step {i+1}: {result['action']}")
            print(f"  OI: {result['order_imbalance']:.4f}")
            print(f"  Price: ${result['current_price']:,.2f}")
            status = result['portfolio_status']
            print(f"  Portfolio: ${status['portfolio_value']:,.2f}")
            print(f"  P&L: ${status['pnl']:,.2f} ({status['pnl_percent']:.2f}%)")
            print(f"  Position: {status['position']}")
            print()
    
    # Show final performance
    print("Final Performance:")
    performance = strategy.get_strategy_performance()
    for key, value in performance.items():
        if isinstance(value, float):
            print(f"  {key}: {value:.4f}")
        else:
            print(f"  {key}: {value}")
    
    print()
    print("Trade History:")
    trade_history = strategy.paper_trader.get_trade_history()
    if not trade_history.empty:
        print(trade_history[['timestamp', 'type', 'price', 'amount', 'order_imbalance']])
    else:
        print("No trades executed during test.")


if __name__ == "__main__":
    test_trading_strategy()