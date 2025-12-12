import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { watchlistAPI } from '../../services/api';

interface WatchlistItem {
  symbol: string;
  companyName: string;
  currentPrice: number;
  change_percent?: number | null;  // Match backend field name
  change?: number | null;
  direction?: string;
  marketOpen?: boolean;
  addedAt?: string;
}

interface WatchlistState {
  items: WatchlistItem[];
  isLoading: boolean;
  error: string | null;
  newSymbol: string;
  marketOpen: boolean;
}

const initialState: WatchlistState = {
  items: [],
  isLoading: false,
  error: null,
  newSymbol: '',
  marketOpen: false,
};

// Async thunks
export const fetchWatchlist = createAsyncThunk(
  'watchlist/fetch',
  async (_, { rejectWithValue }) => {
    try {
      const response = await watchlistAPI.getAll();
      console.log('Watchlist API Response:', response.data);
      
      // Handle response structure
      let stocks = [];
      let marketOpen = false;
      
      if (response.data && response.data.stocks && Array.isArray(response.data.stocks)) {
        stocks = response.data.stocks;
        marketOpen = response.data.marketOpen || false;
      } else if (Array.isArray(response.data)) {
        stocks = response.data;
        marketOpen = false;
      }
      
      return { stocks, marketOpen };
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to fetch watchlist');
    }
  }
);

export const addToWatchlist = createAsyncThunk(
  'watchlist/add',
  async (symbol: string, { rejectWithValue, dispatch }) => {
    try {
      await watchlistAPI.add(symbol.toUpperCase());
      // Refresh the watchlist after adding
      dispatch(fetchWatchlist());
      return symbol;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to add to watchlist');
    }
  }
);

export const removeFromWatchlist = createAsyncThunk(
  'watchlist/remove',
  async (symbol: string, { rejectWithValue, dispatch }) => {
    try {
      await watchlistAPI.remove(symbol);
      // Refresh the watchlist after removing
      dispatch(fetchWatchlist());
      return symbol;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to remove from watchlist');
    }
  }
);

const watchlistSlice = createSlice({
  name: 'watchlist',
  initialState,
  reducers: {
    setNewSymbol: (state, action: PayloadAction<string>) => {
      state.newSymbol = action.payload;
    },
    clearError: (state) => {
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch watchlist
      .addCase(fetchWatchlist.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchWatchlist.fulfilled, (state, action) => {
        state.isLoading = false;
        state.items = action.payload.stocks;
        state.marketOpen = action.payload.marketOpen;
        state.error = null;
      })
      .addCase(fetchWatchlist.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Add to watchlist
      .addCase(addToWatchlist.pending, (state) => {
        state.error = null;
      })
      .addCase(addToWatchlist.fulfilled, (state) => {
        state.newSymbol = '';
        state.error = null;
      })
      .addCase(addToWatchlist.rejected, (state, action) => {
        state.error = action.payload as string;
      })
      // Remove from watchlist
      .addCase(removeFromWatchlist.pending, (state) => {
        state.error = null;
      })
      .addCase(removeFromWatchlist.rejected, (state, action) => {
        state.error = action.payload as string;
      });
  },
});

export const { setNewSymbol, clearError } = watchlistSlice.actions;
export default watchlistSlice.reducer;
