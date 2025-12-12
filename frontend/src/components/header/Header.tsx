import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { ChevronDownIcon, GridIcon } from "../../icons";
import { ThemeToggleButton } from "../common/ThemeToggleButton";
import UserDropdown from "./UserDropdown";
import SyncButton from "./SyncButton";
import SearchBar from "../SearchBar";

// Navigation Items Configuration
const navItems = [
  {
    icon: <GridIcon className="w-5 h-5" />,
    name: "Trading Dashboard",
    subItems: [
      { name: "Overview", path: "/dashboard", pro: false },
      { name: "Positions", path: "/positions", pro: false },
      { name: "Orders", path: "/orders", pro: false },
      { name: "Option Chain", path: "/option-chain", pro: false, new: false },
    ],
  },
  {
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
      </svg>
    ),
    name: "Market Data",
    subItems: [
      { name: "Watchlist", path: "/watchlist", pro: false },
      { name: "Market Overview", path: "/market", pro: false },
    ],
  }
];

interface HeaderProps {
  onClick?: () => void;
  onToggle?: () => void;
}

const Header: React.FC<HeaderProps> = () => {
  const location = useLocation();
  const isActive = (path: string) => location.pathname === path;

  return (
    <header className="sticky top-0 z-50 flex w-full bg-white border-b border-gray-200 dark:border-gray-800 dark:bg-gray-900 shadow-sm">
      <div className="flex items-center w-full px-4 py-3 lg:px-6">

        {/* Logo */}
        <Link to="/" className="flex items-center gap-2 mr-8">
          <img
            className="dark:hidden"
            src="/images/logo/logo.svg"
            alt="Logo"
            width={140}
            height={36}
          />
          <img
            className="hidden dark:block"
            src="/images/logo/logo-dark.svg"
            alt="Logo"
            width={140}
            height={36}
          />
        </Link>

        {/* Desktop Navigation */}
        <nav className="hidden lg:flex items-center gap-6">
          {navItems.map((item) => (
            <div key={item.name} className="relative group">
              <button className="flex items-center gap-1.5 text-sm font-medium text-gray-700 hover:text-blue-600 dark:text-gray-200 dark:hover:text-blue-400 transition-colors py-2">
                {item.icon}
                <span>{item.name}</span>
                <ChevronDownIcon className="w-4 h-4 transition-transform group-hover:rotate-180" />
              </button>

              {/* Dropdown Menu */}
              <div className="absolute left-0 top-full pt-2 w-56 opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 transform translate-y-2 group-hover:translate-y-0">
                <div className="bg-white dark:bg-gray-800 rounded-xl shadow-xl border border-gray-100 dark:border-gray-700 overflow-hidden py-1">
                  {item.subItems.map((subItem) => (
                    <Link
                      key={subItem.path}
                      to={subItem.path}
                      className={`block px-4 py-2.5 text-sm transition-colors ${isActive(subItem.path)
                          ? "bg-blue-50 text-blue-600 dark:bg-gray-700 dark:text-blue-400"
                          : "text-gray-700 hover:bg-gray-50 dark:text-gray-300 dark:hover:bg-gray-700"
                        }`}
                    >
                      <div className="flex items-center justify-between">
                        {subItem.name}
                        {subItem.pro && (
                          <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-blue-100 text-blue-600">Pro</span>
                        )}
                        {/* {subItem.new && (
                          <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-green-100 text-green-600">New</span>
                        )} */}
                      </div>
                    </Link>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </nav>

        {/* Spacer */}
        <div className="flex-1" />

        {/* Right Actions */}
        <div className="flex items-center gap-3 lg:gap-4">
          <div className="hidden md:block w-64">
            <SearchBar />
          </div>

          <SyncButton />

          <div className="h-8 w-px bg-gray-200 dark:bg-gray-700 mx-1 hidden lg:block"></div>

          <ThemeToggleButton />
          <UserDropdown />
        </div>
      </div>
    </header>
  );
};

export default Header;
