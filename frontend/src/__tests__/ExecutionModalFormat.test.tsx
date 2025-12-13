import React from 'react';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import StrategyExecutionModal from '../components/StrategyExecutionModal';

// Mock contexts
const mockUser = { current_balance: 100000 };
jest.mock('../context/AuthContext', () => ({
  useAuth: () => ({ user: mockUser })
}));

// Mock lucide-react
jest.mock('lucide-react', () => ({
  X: () => null,
  CheckCircle2: () => null,
  AlertCircle: () => null,
  Loader2: () => null,
  Wallet: () => null,
  ArrowRight: () => null,
  ShieldCheck: () => null,
  RefreshCw: () => null,
  Info: () => null,
  ChevronDown: () => null
}));

// Mock API
jest.mock('../services/api', () => ({
  __esModule: true,
  default: { post: jest.fn() },
  accountAPI: { getBalance: jest.fn().mockResolvedValue({ data: { cash: 100000 } }) }
}));

describe('StrategyExecutionModal Option Formatting', () => {
  const mockProps = {
    isOpen: true,
    onClose: jest.fn(),
    strategyLegs: [
      {
        type: 'call' as const,
        strike: 26250,
        premium: 100,
        quantity: 50,
        action: 'sell' as const,
        expiry: '2025-03-26'
      }
    ],
    strategySummary: {
      maxProfit: 5000,
      maxLoss: Infinity,
      breakEvenPoints: [26350],
      netCost: -5000,
      strategy: 'Short Call',
      requiredMargin: 100000
    },
    selectedInstrument: { symbol_name: 'NIFTY' },
    selectedExpiry: '2025-03-26'
  };

  test('displays option contract in professional format (NIFTY 26 MAR 26250 CE)', () => {
    render(<StrategyExecutionModal {...mockProps} />);

    // Look for the formatted text
    // The component should render "NIFTY 26 MAR 26250 CE"
    const formattedText = screen.getByText(/NIFTY 26 MAR 26250 CE/i);
    expect(formattedText).toBeInTheDocument();
  });

  test('displays correct side badge (SELL)', () => {
    render(<StrategyExecutionModal {...mockProps} />);
    const sideBadge = screen.getByText('sell');
    expect(sideBadge).toBeInTheDocument();
    expect(sideBadge).toHaveClass('text-rose-700'); // Check styling
  });
});
