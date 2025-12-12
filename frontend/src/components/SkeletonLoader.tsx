import React from 'react';

interface SkeletonCardProps {
  className?: string;
}

export const SkeletonCard: React.FC<SkeletonCardProps> = ({ className = '' }) => (
  <div className={`bg-white rounded-lg shadow p-6 ${className}`}>
    <div className="h-4 bg-gray-200 rounded w-24 mb-4 animate-pulse"></div>
    <div className="h-8 bg-gray-200 rounded w-32 mb-2 animate-pulse"></div>
    <div className="h-3 bg-gray-200 rounded w-20 animate-pulse"></div>
  </div>
);

interface SkeletonTableProps {
  rows?: number;
  columns?: number;
  columnWidths?: string[];
}

export const SkeletonTable: React.FC<SkeletonTableProps> = ({ 
  rows = 5, 
  columns = 6,
  columnWidths = ['w-20', 'w-16', 'w-12', 'w-14', 'w-16', 'w-14']
}) => (
  <div className="overflow-x-auto">
    <table className="w-full">
      <thead className="bg-gray-50 border-b border-gray-200">
        <tr>
          {Array.from({ length: columns }).map((_, i) => (
            <th key={i} className="px-6 py-3">
              <div className={`h-3 bg-gray-200 rounded ${columnWidths[i] || 'w-12'} animate-pulse`}></div>
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-gray-200">
        {Array.from({ length: rows }).map((_, rowIndex) => (
          <tr key={rowIndex} className="hover:bg-gray-50">
            {Array.from({ length: columns }).map((_, colIndex) => (
              <td key={colIndex} className="px-6 py-4">
                <div className={`h-4 bg-gray-200 rounded ${columnWidths[colIndex] || 'w-12'} animate-pulse`}></div>
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);

interface SkeletonTabsProps {
  tabs?: number;
  width?: string;
}

export const SkeletonTabs: React.FC<SkeletonTabsProps> = ({ 
  tabs = 2, 
  width = 'w-32' 
}) => (
  <div className="flex gap-4 mb-6">
    {Array.from({ length: tabs }).map((_, i) => (
      <div key={i} className={`h-10 bg-gray-200 rounded ${width} animate-pulse`}></div>
    ))}
  </div>
);

interface SkeletonPageHeaderProps {
  title?: string;
  subtitle?: string;
}

export const SkeletonPageHeader: React.FC<SkeletonPageHeaderProps> = ({ 
  title = 'w-48',
  subtitle = 'w-64'
}) => (
  <div className="mb-8">
    <div className={`h-8 bg-gray-200 rounded ${title} mb-2 animate-pulse`}></div>
    <div className={`h-5 bg-gray-200 rounded ${subtitle} animate-pulse`}></div>
  </div>
);
