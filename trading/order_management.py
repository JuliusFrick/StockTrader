"""
Order Management System (OMS)

This module implements the Order Management System that acts as the gateway
to the exchange, with safety features and risk management.
"""

from typing import Dict, Any, Optional, List
from datetime import datetime
import pandas as pd
from .paper_trader import PaperTrader
from .trading_strategy import TradingStrategy


class OrderManagementSystem:
    """
    Order Management System with safety features and risk management.
    
    Attributes:
        paper_trader (PaperTrader): Paper trading simulation
        trading_strategy (TradingStrategy): Trading strategy implementation
        max_drawdown (float): Maximum allowed drawdown
        max_trade_size (float): Maximum trade size as percentage of portfolio
        max_position_size (float): Maximum position size as percentage of portfolio
        trade_log (list): Log of all trades and system events
        emergency_stop (bool): Emergency stop flag
    """
    
    def __init__(self, trading_strategy: TradingStrategy, 
                 max_drawdown: float = 0.1, max_trade_size: float = 0.05,
                 max_position_size: float = 0.2):
        """
        Initialize Order Management System.
        
        Args:
            trading_strategy: Trading strategy instance
            max_drawdown: Maximum allowed drawdown (default: 10%)
            max_trade_size: Maximum trade size as % of portfolio (default: 5%)
            max_position_size: Maximum position size as % of portfolio (default: 20%)
        """
        self.trading_strategy = trading_strategy
        self.paper_trader = trading_strategy.paper_trader
        self.max_drawdown = max_drawdown
        self.max_trade_size = max_trade_size
        self.max_position_size = max_position_size
        self.trade_log = []
        self.emergency_stop = False
    
    def _log_event(self, event_type: str, message: str, 
                  data: Optional[Dict[str, Any]] = None):
        """
        Log system events.
        
        Args:
            event_type: Type of event
            message: Event message
            data: Additional event data
        """
        log_entry = {
            'timestamp': datetime.now(),
            'event_type': event_type,
            'message': message,
            'data': data or {}
        }
        self.trade_log.append(log_entry)
    
    def _check_risk_limits(self, trade_type: str, price: float, amount: float) -> bool:
        """
        Check if trade violates risk limits.
        
        Args:
            trade_type: 'buy' or 'sell'
            price: Trade price
            amount: Trade amount
            
        Returns:
            bool: True if trade is within limits, False otherwise
        """
        portfolio_value = self.paper_trader._calculate_portfolio_value(price)
        
        # Check emergency stop
        if self.emergency_stop:
            self._log_event('risk_violation', 'Emergency stop activated')
            return False
            
        # Check drawdown
        drawdown = (self.paper_trader.starting_balance - portfolio_value) / self.paper_trader.starting_balance
        if drawdown >= self.max_drawdown:
            self._log_event('risk_violation', f'Max drawdown exceeded: {drawdown:.2%}')
            self.emergency_stop = True
            return False
            
        # Check trade size
        if trade_type == 'buy':
            trade_value = amount * price
            trade_size_pct = trade_value / portfolio_value
            if trade_size_pct > self.max_trade_size:
                self._log_event('risk_violation', 
                               f'Trade size exceeds limit: {trade_size_pct:.2%} > {self.max_trade_size:.2%}')
                return False
                
            # Check position size after trade
            new_asset_balance = self.paper_trader.asset_balance + amount
            position_value = new_asset_balance * price
            position_size_pct = position_value / (portfolio_value - trade_value + position_value)
            if position_size_pct > self.max_position_size:
                self._log_event('risk_violation', 
                               f'Position size would exceed limit: {position_size_pct:.2%} > {self.max_position_size:.2%}')
                return False
        
        return True
    
    def execute_trade_with_risk_control(self, trade_type: str, price: float, 
                                       amount: float, order_imbalance: float) -> bool:
        """
        Execute trade with risk management controls.
        
        Args:
            trade_type: 'buy' or 'sell'
            price: Execution price
            amount: Trade amount
            order_imbalance: Current order imbalance
            
        Returns:
            bool: True if trade executed successfully, False otherwise
        """
        # Check risk limits first
        if not self._check_risk_limits(trade_type, price, amount):
            return False
            
        # Execute trade through paper trader
        success = self.paper_trader.execute_trade(trade_type, price, amount, order_imbalance)
        
        if success:
            self._log_event('trade_executed', f'{trade_type.upper()} order executed', {
                'price': price,
                'amount': amount,
                'order_imbalance': order_imbalance
            })
        else:
            self._log_event('trade_failed', f'{trade_type.upper()} order failed', {
                'price': price,
                'amount': amount,
                'order_imbalance': order_imbalance
            })
            
        return success
    
    def process_order_book_update(self, order_book_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process order book update with OMS controls.
        
        Args:
            order_book_data: Order book data
            
        Returns:
            dict: Processing result with OMS status
        """
        if self.emergency_stop:
            return {
                'action': 'oms_blocked',
                'reason': 'emergency_stop_activated',
                'oms_status': self.get_oms_status()
            }
            
        # Process through trading strategy
        result = self.trading_strategy.process_order_book_update(order_book_data)
        
        # Add OMS-specific information
        result['oms_status'] = self.get_oms_status()
        
        return result
    
    def get_oms_status(self) -> Dict[str, Any]:
        """
        Get current OMS status.
        
        Returns:
            dict: OMS status information
        """
        current_price = self.price_history[-1] if hasattr(self, 'price_history') and self.price_history else 50000
        portfolio_value = self.paper_trader._calculate_portfolio_value(current_price)
        
        drawdown = (self.paper_trader.starting_balance - portfolio_value) / self.paper_trader.starting_balance
        
        return {
            'emergency_stop': self.emergency_stop,
            'current_drawdown': drawdown,
            'max_drawdown_limit': self.max_drawdown,
            'portfolio_value': portfolio_value,
            'risk_limits_ok': not self.emergency_stop and drawdown < self.max_drawdown
        }
    
    def get_event_log(self) -> pd.DataFrame:
        """
        Get event log as DataFrame.
        
        Returns:
            pd.DataFrame: Event log
        """
        if not self.trade_log:
            return pd.DataFrame()
            
        return pd.DataFrame(self.trade_log)
    
    def reset(self):
        """Reset the Order Management System."""
        self.trade_log = []
        self.emergency_stop = False


def test_order_management():
    """Test the Order Management System."""
    print("Testing Order Management System:")
    print("=" * 60)
    
    # Initialize trading strategy
    strategy = TradingStrategy(
        initial_balance=10000,
        trading_pair='BTC/USDT',
        regression_window=5,
        oi_threshold=0.05,
        trade_amount=0.01
    )
    
    # Initialize OMS with conservative risk limits
    oms = OrderManagementSystem(
        trading_strategy=strategy,
        max_drawdown=0.05,  # 5% max drawdown
        max_trade_size=0.02,  # 2% max trade size
        max_position_size=0.1  # 10% max position size
    )
    
    # Test data with some risky scenarios
    test_data = [
        # Normal trading
        {'bids': [[50000.0, 1.0]], 'asks': [[50001.0, 1.5]]},
        {'bids': [[50001.0, 1.5]], 'asks': [[50001.5, 1.2]]},
        
        # Large price drop to test drawdown protection
        {'bids': [[45000.0, 0.5]], 'asks': [[45001.0, 2.0]]},
        {'bids': [[44000.0, 0.3]], 'asks': [[44001.0, 2.5]]},
        
        # Recovery
        {'bids': [[46000.0, 0.8]], 'asks': [[46001.0, 1.8]]},
        {'bids': [[47000.0, 1.2]], 'asks': [[47001.0, 1.5]]},
    ]
    
    print("Processing order book updates with OMS controls...")
    print()
    
    for i, data in enumerate(test_data):
        result = oms.process_order_book_update(data)
        
        print(f"Step {i+1}:")
        print(f"  Action: {result['action']}")
        print(f"  OI: {result['order_imbalance']:.4f}")
        print(f"  Price: ${result['current_price']:,.2f}")
        
        oms_status = result['oms_status']
        print(f"  OMS Drawdown: {oms_status['current_drawdown']:.2%}")
        print(f"  Emergency Stop: {oms_status['emergency_stop']}")
        print(f"  Risk Limits OK: {oms_status['risk_limits_ok']}")
        
        status = result['portfolio_status']
        print(f"  Portfolio: ${status['portfolio_value']:,.2f}")
        print(f"  P&L: ${status['pnl']:,.2f} ({status['pnl_percent']:.2f}%)")
        print()
    
    # Show OMS event log
    print("OMS Event Log:")
    event_log = oms.get_event_log()
    if not event_log.empty:
        print(event_log[['timestamp', 'event_type', 'message']])
    else:
        print("No OMS events logged.")
    
    print()
    print("Final OMS Status:")
    final_status = oms.get_oms_status()
    for key, value in final_status.items():
        if isinstance(value, float):
            print(f"  {key}: {value:.4f}")
        else:
            print(f"  {key}: {value}")


if __name__ == "__main__":
    test_order_management()