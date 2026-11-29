import React from 'react'

// Simple virtualized list - renders all items (fallback for react-window v2 compatibility)
interface VirtualListProps<T> {
  items: T[]
  itemHeight: number
  containerHeight?: number
  renderItem: (item: T, index: number, style: React.CSSProperties) => React.ReactNode
  className?: string
  overscanCount?: number
}

export function VirtualList<T>({
  items,
  itemHeight,
  containerHeight = 400,
  renderItem,
  className,
  overscanCount = 5,
}: VirtualListProps<T>) {
  const startIndex = 0
  const endIndex = Math.min(items.length, Math.ceil(containerHeight / itemHeight) + overscanCount)

  return (
    <div className={className} style={{ height: containerHeight, overflow: 'auto' }}>
      <div style={{ height: items.length * itemHeight }}>
        {items.slice(startIndex, endIndex).map((item, index) => (
          <div
            key={index + startIndex}
            style={{
              position: 'absolute',
              top: (index + startIndex) * itemHeight,
              left: 0,
              right: 0,
              height: itemHeight,
            }}
          >
            {renderItem(item, index + startIndex, {})}
          </div>
        ))}
      </div>
    </div>
  )
}

// Simple virtualized table - renders all rows (fallback for react-window v2 compatibility)
interface VirtualTableProps<T> {
  data: T[]
  columns: {
    key: string
    header: string
    width: number
    render?: (row: T, rowIndex: number) => React.ReactNode
    className?: string
  }[]
  // itemHeight?: number (not used in simple implementation)
  containerHeight?: number
  onRowClick?: (row: T, index: number) => void
  className?: string
}

export function VirtualTable<T>({
  data,
  columns,
  // _itemHeight is ignored in simple implementation
  containerHeight = 400,
  onRowClick,
  className,
}: VirtualTableProps<T>) {
  const totalWidth = columns.reduce((sum, col) => sum + col.width, 0)

  return (
    <div className={className} style={{ height: containerHeight, overflow: 'auto' }}>
      <table className="w-full" style={{ minWidth: totalWidth }}>
        <thead className="border-b border-gray-200 sticky top-0 bg-white">
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                className="text-left p-4 font-medium text-gray-500"
                style={{ width: col.width, minWidth: col.width }}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {data.map((row, rowIndex) => (
            <tr key={rowIndex} onClick={() => onRowClick?.(row, rowIndex)}>
              {columns.map((col) => (
                <td
                  key={col.key}
                  className={col.className}
                  style={{ width: col.width, minWidth: col.width, padding: '0.5rem 1rem', verticalAlign: 'middle' }}
                >
                  {col.render ? col.render(row, rowIndex) : String((row as any)[col.key])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// Simple virtualized table with clickable rows
interface ClickableVirtualTableProps<T> {
  data: T[]
  columns: {
    key: string
    header: string
    width: number
    render?: (row: T, rowIndex: number) => React.ReactNode
    className?: string
  }[]
  // itemHeight?: number (not used in simple implementation)
  containerHeight?: number
  onRowClick?: (row: T, index: number) => void
  className?: string
  selectedIndex?: number
}

export function ClickableVirtualTable<T>({
  data,
  columns,
  // _itemHeight is ignored in simple implementation
  containerHeight = 400,
  onRowClick,
  className,
  selectedIndex = -1,
}: ClickableVirtualTableProps<T>) {
  const totalWidth = columns.reduce((sum, col) => sum + col.width, 0)

  return (
    <div className={className} style={{ height: containerHeight, overflow: 'auto' }}>
      <table className="w-full" style={{ minWidth: totalWidth }}>
        <thead className="border-b border-gray-200 sticky top-0 bg-white">
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                className="text-left p-4 font-medium text-gray-500"
                style={{ width: col.width, minWidth: col.width }}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((row, rowIndex) => {
            const isSelected = rowIndex === selectedIndex
            return (
              <tr
                key={rowIndex}
                onClick={() => onRowClick?.(row, rowIndex)}
                className={onRowClick ? 'cursor-pointer hover:bg-gray-50' : ''}
                style={{ backgroundColor: isSelected ? '#eff6ff' : undefined }}
              >
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={col.className}
                    style={{ width: col.width, minWidth: col.width, padding: '0.5rem 1rem', verticalAlign: 'middle' }}
                  >
                    {col.render ? col.render(row, rowIndex) : String((row as any)[col.key])}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}