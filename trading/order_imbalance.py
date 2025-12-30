"""
Order Imbalance Calculator

This module implements the Order Imbalance (OI) strategy as described in the
academic paper. It calculates the imbalance between buy and sell orders to
detect momentum in the market.
"""

from typing import Dict, Any, Optional
import pandas as pd


class OrderImbalanceCalculator:
    """
    Calculate Order Imbalance (OI) based on Level 2 order book data.
    
    The Order Imbalance is calculated as:
    OI_t = δV_t^Bid - δV_t^Ask
    
    Where δV represents the change in volume adjusted for price shifts.
    
    Attributes:
        previous_bid_price (float): Previous bid price
        previous_bid_volume (float): Previous bid volume
        previous_ask_price (float): Previous ask price  
        previous_ask_volume (float): Previous ask volume
        oi_history (list): History of OI values
        price_history (list): History of prices
    """
    
    def __init__(self):
        """Initialize Order Imbalance Calculator."""
        self.previous_bid_price = None
        self.previous_bid_volume = None
        self.previous_ask_price = None
        self.previous_ask_volume = None
        self.oi_history = []
        self.price_history = []
    
    def _calculate_delta_volume(self, current_price: float, previous_price: float, 
                              current_volume: float, previous_volume: float) -> float:
        """
        Calculate delta volume based on price changes.
        
        Args:
            current_price: Current price
            previous_price: Previous price
            current_volume: Current volume
            previous_volume: Previous volume
            
        Returns:
            float: Delta volume
        """
        if previous_price is None or previous_volume is None:
            return 0.0
            
        if current_price > previous_price:
            # Price increased: aggressive buying
            return current_volume
        elif current_price < previous_price:
            # Price decreased: buying pressure fading
            return 0.0
        else:
            # Price unchanged: standard fluctuation
            return current_volume - previous_volume
    
    def calculate_order_imbalance(self, order_book_data: Dict[str, Any]) -> float:
        """
        Calculate Order Imbalance from order book data.
        
        Args:
            order_book_data: Dictionary containing order book data
                           Expected structure: {
                               'bids': [[price, volume], ...],
                               'asks': [[price, volume], ...]
                           }
            
        Returns:
            float: Order Imbalance value
        """
        try:
            # Extract best bid and ask
            best_bid = order_book_data['bids'][0] if order_book_data['bids'] else None
            best_ask = order_book_data['asks'][0] if order_book_data['asks'] else None
            
            if not best_bid or not best_ask:
                return 0.0
                
            current_bid_price, current_bid_volume = float(best_bid[0]), float(best_bid[1])
            current_ask_price, current_ask_volume = float(best_ask[0]), float(best_ask[1])
            
            # Calculate delta volumes
            delta_bid = self._calculate_delta_volume(
                current_bid_price, self.previous_bid_price,
                current_bid_volume, self.previous_bid_volume
            )
            
            delta_ask = self._calculate_delta_volume(
                current_ask_price, self.previous_ask_price,
                current_ask_volume, self.previous_ask_volume
            )
            
            # Calculate Order Imbalance: OI = δV^Bid - δV^Ask
            order_imbalance = delta_bid - delta_ask
            
            # Update previous values
            self.previous_bid_price = current_bid_price
            self.previous_bid_volume = current_bid_volume
            self.previous_ask_price = current_ask_price
            self.previous_ask_volume = current_ask_volume
            
            # Store history
            self.oi_history.append(order_imbalance)
            self.price_history.append(current_bid_price)
            
            return order_imbalance
            
        except (KeyError, IndexError, ValueError) as e:
            print(f"Error calculating order imbalance: {e}")
            return 0.0
    
    def get_recent_history(self, window: int = 10) -> pd.DataFrame:
        """
        Get recent history of OI and price data.
        
        Args:
            window: Number of recent data points to return
            
        Returns:
            pd.DataFrame: DataFrame with OI and price history
        """
        if len(self.oi_history) == 0:
            return pd.DataFrame()
            
        start_idx = max(0, len(self.oi_history) - window)
        history_data = {
            'order_imbalance': self.oi_history[start_idx:],
            'price': self.price_history[start_idx:]
        }
        
        return pd.DataFrame(history_data)
    
    def reset(self):
        """Reset the calculator state."""
        self.previous_bid_price = None
        self.previous_bid_volume = None
        self.previous_ask_price = None
        self.previous_ask_volume = None
        self.oi_history = []
        self.price_history = []


def test_order_imbalance():
    """Test the Order Imbalance Calculator."""
    calculator = OrderImbalanceCalculator()
    
    # Test data - simulating order book updates
    test_data = [
        {
            'bids': [[50000.0, 1.0]],  # price, volume
            'asks': [[50001.0, 1.5]]
        },
        {
            'bids': [[50001.0, 1.2]],  # price increased
            'asks': [[50002.0, 1.3]]
        },
        {
            'bids': [[50001.0, 1.5]],  # price unchanged, volume increased
            'asks': [[50001.5, 1.1]]
        },
        {
            'bids': [[50000.5, 0.8]],  # price decreased
            'asks': [[50001.0, 1.8]]
        }
    ]
    
    print("Testing Order Imbalance Calculator:")
    print("=" * 50)
    
    for i, data in enumerate(test_data):
        oi = calculator.calculate_order_imbalance(data)
        print(f"Step {i+1}:")
        print(f"  Bid: {data['bids'][0][0]} (vol: {data['bids'][0][1]})")
        print(f"  Ask: {data['asks'][0][0]} (vol: {data['asks'][0][1]})")
        print(f"  Order Imbalance: {oi:.4f}")
        print(f"  Interpretation: {'BUY pressure' if oi > 0 else 'SELL pressure' if oi < 0 else 'Neutral'}")
        print()
    
    # Show recent history
    history = calculator.get_recent_history()
    print("Recent History:")
    print(history)


if __name__ == "__main__":
    test_order_imbalance()