import { useState, useEffect, useRef, useCallback } from "react";
import { instrumentsAPI } from "../services/api";
import { useNavigate } from "react-router";

interface SearchResult {
  id: number;
  symbol: string;
  name: string;
  exchange: string;
  segment: string;
  security_id: number;
  instrument_classification?: string;
  display_badge?: {
    type: string;
    text: string;
    color: string;
    bg_color: string;
  };
  search_display_name?: string;
}



const SearchBar: React.FC = () => {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const searchRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  // Reset search state when query changes
  const resetSearch = useCallback(() => {
    setResults([]);
    setOffset(0);
    setHasMore(false);
    setTotal(0);
    setSelectedIndex(0);
  }, []);

  // Load search results
  const loadResults = useCallback(async (searchQuery: string, searchOffset: number = 0, isLoadMore: boolean = false) => {
    if (searchQuery.length < 2) {
      if (!isLoadMore) {
        setResults([]);
        setIsOpen(false);
      }
      return;
    }

    if (isLoadMore) {
      setIsLoadingMore(true);
    } else {
      setIsLoading(true);
      resetSearch();
    }

    try {
      const response = await instrumentsAPI.publicSearch(searchQuery, 10, searchOffset);
      if (response.data && response.data.results && Array.isArray(response.data.results)) {
        const newResults = response.data.results;

        if (isLoadMore) {
          setResults(prev => [...prev, ...newResults]);
        } else {
          setResults(newResults);
        }

        setHasMore(response.data.has_more);
        setTotal(response.data.total);
        setOffset(searchOffset + newResults.length);
        setIsOpen(true);

        if (!isLoadMore) {
          setSelectedIndex(0);
        }
      } else {
        if (!isLoadMore) {
          setResults([]);
          setIsOpen(false);
        }
      }
    } catch (error) {
      console.error("Search error:", error);
      if (!isLoadMore) {
        setResults([]);
        setIsOpen(false);
      }
    } finally {
      setIsLoading(false);
      setIsLoadingMore(false);
    }
  }, [resetSearch]);

  useEffect(() => {
    const timeoutId = setTimeout(() => {
      if (query) {
        loadResults(query, 0, false);
      }
    }, 300);
    return () => clearTimeout(timeoutId);
  }, [query, loadResults]);

  // Handle scroll for infinite loading
  const handleScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    const element = e.currentTarget;
    if (element && hasMore && !isLoadingMore) {
      const { scrollTop, scrollHeight, clientHeight } = element;
      // Load more when scrolled to 80% of the dropdown
      if (scrollTop + clientHeight >= scrollHeight * 0.8) {
        loadResults(query, offset, true);
      }
    }
  }, [hasMore, isLoadingMore, query, offset, loadResults]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!isOpen || results.length === 0) return;

    switch (e.key) {
      case "ArrowDown":
        e.preventDefault();
        setSelectedIndex((prev) => (prev + 1) % results.length);
        break;
      case "ArrowUp":
        e.preventDefault();
        setSelectedIndex((prev) => (prev - 1 + results.length) % results.length);
        break;
      case "Enter":
        e.preventDefault();
        if (results[selectedIndex]) {
          handleSelectInstrument(results[selectedIndex]);
        }
        break;
      case "Escape":
        setIsOpen(false);
        inputRef.current?.blur();
        break;
    }
  };

  const handleSelectInstrument = (instrument: SearchResult) => {
    setQuery("");
    setIsOpen(false);
    resetSearch();
    navigate(`/market/instrument/${instrument.symbol}`);
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setQuery(e.target.value);
    setIsOpen(true);
  };

  const handleFocus = () => {
    if (query.length >= 2 && results.length > 0) {
      setIsOpen(true);
    }
  };

  const getInstrumentBadge = (instrument: SearchResult) => {
    if (instrument.display_badge) {
      return instrument.display_badge;
    }

    // Fallback logic if display_badge is not available
    if (instrument.instrument_classification?.includes('Option')) {
      const optionType = instrument.instrument_classification.includes('CE') ? 'CE' : 'PE';
      return {
        type: 'option',
        text: optionType,
        color: optionType === 'CE' ? '#10B981' : '#EF4444',
        bg_color: optionType === 'CE' ? '#10B98120' : '#EF444420'
      };
    }

    if (instrument.instrument_classification?.includes('Future')) {
      return {
        type: 'future',
        text: 'FUT',
        color: '#6366F1',
        bg_color: '#6366F120'
      };
    }

    if (instrument.instrument_classification?.includes('Equity')) {
      return {
        type: 'equity',
        text: 'EQ',
        color: '#059669',
        bg_color: '#05966920'
      };
    }

    if (instrument.instrument_classification?.includes('Commodity')) {
      return {
        type: 'commodity',
        text: 'MCX',
        color: '#F59E0B',
        bg_color: '#F59E0B20'
      };
    }

    return {
      type: 'default',
      text: 'OTH',
      color: '#6B7280',
      bg_color: '#6B728020'
    };
  };

  const formatInstrumentName = (instrument: SearchResult) => {
    // Use enhanced display name if available, otherwise fallback to original logic
    if (instrument.search_display_name) {
      return instrument.search_display_name;
    }

    const exchangeSegment = `${instrument.exchange}_${instrument.segment}`;
    return `${instrument.name} (${exchangeSegment})`;
  };

  return (
    <div ref={searchRef} className="relative w-full max-w-full">
      <div className="relative">
        <button className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-400">
          <svg
            className="fill-current"
            width="20"
            height="20"
            viewBox="0 0 20 20"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            <path
              fillRule="evenodd"
              clipRule="evenodd"
              d="M3.04175 9.37363C3.04175 5.87693 5.87711 3.04199 9.37508 3.04199C12.8731 3.04199 15.7084 5.87693 15.7084 9.37363C15.7084 12.8703 12.8731 15.7053 9.37508 15.7053C5.87711 15.7053 3.04175 12.8703 3.04175 9.37363ZM9.37508 1.54199C5.04902 1.54199 1.54175 5.04817 1.54175 9.37363C1.54175 13.6991 5.04902 17.2053 9.37508 17.2053C11.2674 17.2053 13.003 16.5344 14.357 15.4176L17.177 18.238C17.4699 18.5309 17.9448 18.5309 18.2377 18.238C18.5306 17.9451 18.5306 17.4703 18.2377 17.1774L15.418 14.3573C16.5365 13.0033 17.2084 11.2669 17.2084 9.37363C17.2084 5.04817 13.7011 1.54199 9.37508 1.54199Z"
              fill=""
            />
          </svg>
        </button>
        <input
          ref={inputRef}
          type="text"
          value={query}
          onChange={handleInputChange}
          onFocus={handleFocus}
          onKeyDown={handleKeyDown}
          placeholder="Search instruments (e.g., RELIANCE, BANKNIFTY, USDINR)..."
          className="h-12 w-full rounded-xl border border-gray-200 bg-white py-3 pl-12 pr-4 text-sm text-gray-800 shadow-theme-xs placeholder:text-gray-400 focus:border-brand-300 focus:outline-hidden focus:ring-3 focus:ring-brand-500/10 dark:border-gray-800 dark:bg-gray-900 dark:text-white/90 dark:placeholder:text-white/30 dark:focus:border-brand-800"
        />
        {isLoading && (
          <div className="absolute right-4 top-1/2 -translate-y-1/2">
            <div className="h-4 w-4 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500"></div>
          </div>
        )}
      </div>

      {isOpen && results.length > 0 && (
        <div
          className="absolute top-full left-0 right-0 z-50 mt-2 max-h-96 overflow-y-auto rounded-xl border border-gray-200 bg-white shadow-lg dark:border-gray-700 dark:bg-gray-800"
          onScroll={handleScroll}
        >
          <div className="p-2">
            {results.map((instrument, index) => {
              const badge = getInstrumentBadge(instrument);
              return (
                <div
                  key={`${instrument.id}-${index}`}
                  className={`cursor-pointer rounded-lg px-3 py-3 text-sm transition-colors ${index === selectedIndex
                    ? "bg-brand-50 text-brand-900 dark:bg-brand-900/20 dark:text-brand-100"
                    : "text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                    }`}
                  onClick={() => handleSelectInstrument(instrument)}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <div className="font-medium text-gray-900 dark:text-white truncate">
                          {instrument.symbol}
                        </div>
                        <span
                          className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium"
                          style={{
                            backgroundColor: badge.bg_color,
                            color: badge.color
                          }}
                        >
                          {badge.text}
                        </span>
                      </div>
                      <div className="text-gray-500 dark:text-gray-400 text-xs truncate">
                        {formatInstrumentName(instrument)}
                      </div>
                      <div className="text-gray-400 dark:text-gray-500 text-xs mt-1">
                        {instrument.instrument_classification || instrument.exchange}
                      </div>
                    </div>
                    <div className="ml-2 flex-shrink-0">
                      <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-200">
                        {instrument.exchange}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}

            {/* Loading more indicator */}
            {isLoadingMore && (
              <div className="flex justify-center py-4">
                <div className="h-4 w-4 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500"></div>
              </div>
            )}

            {/* Show more indicator */}
            {hasMore && !isLoadingMore && (
              <div className="text-center py-2 text-xs text-gray-500 dark:text-gray-400">
                Scroll to load more results...
              </div>
            )}
          </div>

          <div className="border-t border-gray-200 dark:border-gray-700 px-3 py-2">
            <div className="flex justify-between items-center">
              <div className="text-xs text-gray-500 dark:text-gray-400">
                Use ↑↓ to navigate, Enter to select, Esc to close
              </div>
              <div className="text-xs text-gray-500 dark:text-gray-400">
                {results.length} of {total} results
              </div>
            </div>
          </div>
        </div>
      )}

      {isOpen && query.length >= 2 && !isLoading && results.length === 0 && (
        <div className="absolute top-full left-0 right-0 z-50 mt-2 rounded-xl border border-gray-200 bg-white shadow-lg dark:border-gray-700 dark:bg-gray-800">
          <div className="p-4 text-center text-sm text-gray-500 dark:text-gray-400">
            No instruments found for "{query}"
          </div>
        </div>
      )}
    </div>
  );
};

export default SearchBar;
