import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import { positionsAPI } from '../../services/api';

interface Position {
  id: string;
  symbol: string;
  quantity: number;
  average_buy_price: number;
  average_sell_price: number;
  current_price: number;
  unrealized_pnl: number;
  total_pnl: number;
  product_type: string;
  position_type: string;
  buy_quantity: number;
  sell_quantity: number;
}

interface PositionsState {
  openPositions: Position[];
  closedPositions: Position[];
  isLoading: boolean;
  error: string | null;
  activeTab: 'open' | 'closed';
}

const initialState: PositionsState = {
  openPositions: [],
  closedPositions: [],
  isLoading: false,
  error: null,
  activeTab: 'open',
};

// Async thunks
export const fetchOpenPositions = createAsyncThunk(
  'positions/fetchOpen',
  async (_, { rejectWithValue }) => {
    try {
      const response = await positionsAPI.getOpen();
      // Handle response structure
      if (response.data && response.data.positions) {
        return response.data.positions;
      } else if (Array.isArray(response.data)) {
        return response.data;
      }
      return [];
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to fetch positions');
    }
  }
);

export const fetchClosedPositions = createAsyncThunk(
  'positions/fetchClosed',
  async (_, { rejectWithValue }) => {
    try {
      const response = await positionsAPI.getClosed();
      // Handle response structure
      if (response.data && response.data.positions) {
        return response.data.positions;
      } else if (Array.isArray(response.data)) {
        return response.data;
      }
      return [];
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to fetch positions');
    }
  }
);

const positionsSlice = createSlice({
  name: 'positions',
  initialState,
  reducers: {
    setActiveTab: (state, action) => {
      state.activeTab = action.payload;
    },
    clearError: (state) => {
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      // Open positions
      .addCase(fetchOpenPositions.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchOpenPositions.fulfilled, (state, action) => {
        state.isLoading = false;
        state.openPositions = action.payload;
        state.error = null;
      })
      .addCase(fetchOpenPositions.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Closed positions
      .addCase(fetchClosedPositions.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchClosedPositions.fulfilled, (state, action) => {
        state.isLoading = false;
        state.closedPositions = action.payload;
        state.error = null;
      })
      .addCase(fetchClosedPositions.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      });
  },
});

export const { setActiveTab, clearError } = positionsSlice.actions;
export default positionsSlice.reducer;
