import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import { ordersAPI } from '../../services/api';

interface Order {
  orderId: number;
  symbol: string;
  side: 'BUY' | 'SELL';
  quantity: number;
  price: number;
  status: string;
  orderType: string;
  createdAt: string;
  executedAt?: string;
}

interface OrdersState {
  openOrders: Order[];
  isLoading: boolean;
  error: string | null;
}

const initialState: OrdersState = {
  openOrders: [],
  isLoading: false,
  error: null,
};

// Fetch all orders (we only show executed/open orders now)
export const fetchOpenOrders = createAsyncThunk(
  'orders/fetchAll',
  async (_, { rejectWithValue }) => {
    try {
      console.log('📦 Fetching all orders...');
      const response = await ordersAPI.getOpen();
      console.log('✅ Orders received:', response.data);
      return Array.isArray(response.data) ? response.data : [];
    } catch (error: any) {
      console.error('❌ Error fetching orders:', error);
      return rejectWithValue(error.response?.data?.message || 'Failed to fetch orders');
    }
  }
);

const ordersSlice = createSlice({
  name: 'orders',
  initialState,
  reducers: {
    clearError: (state) => {
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchOpenOrders.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchOpenOrders.fulfilled, (state, action) => {
        state.isLoading = false;
        state.openOrders = action.payload;
        state.error = null;
      })
      .addCase(fetchOpenOrders.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      });
  },
});

export const { clearError } = ordersSlice.actions;
export default ordersSlice.reducer;
