import { useState } from 'react'
import { api, type Project, type ProjectsSummary } from '../api'
import './SummaryPanel.css'

type Tab = 'details' | 'summary'

export function SummaryPanel({ projects }: { projects: Project[] }) {
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set())
  const [data, setData] = useState<ProjectsSummary | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState<Tab>('details')

  async function handleGenerate() {
    if (selectedIds.size === 0) {
      setError('בחר לפחות פרויקט אחד')
      return
    }
    setLoading(true)
    setError('')
    try {
      const result = await api.projectsSummary(Array.from(selectedIds).sort((a, b) => a - b))
      setData(result)
    } catch (e) {
      setError(`שגיאה: ${e instanceof Error ? e.message : String(e)}`)
    } finally {
      setLoading(false)
    }
  }

  function toggleProject(id: number) {
    const newSet = new Set(selectedIds)
    if (newSet.has(id)) {
      newSet.delete(id)
    } else {
      newSet.add(id)
    }
    setSelectedIds(newSet)
  }

  function selectAll() {
    setSelectedIds(new Set(projects.map((p) => p.id)))
  }

  function clearAll() {
    setSelectedIds(new Set())
  }

  function exportCSV(type: 'details' | 'summary') {
    if (!data) return

    let headers: string[] = []
    let rows: (string | number)[][] = []

    if (type === 'details') {
      headers = ['סוג - עברית', 'סוג - אנגלית', 'בטחון', 'שם קובץ', 'סוג קובץ', 'זמן גילוי', 'פרויקט', 'משך זמן']
      rows = data.details.map((row) => [
        row.species_hebrew,
        row.species_english,
        row.confidence,
        row.media_name,
        row.media_type,
        row.detection_time,
        row.project,
        row.duration || '',
      ])
    } else {
      headers = [
        'סוג - עברית',
        'סוג - אנגלית',
        'מס פרויקטים',
        'סה"כ מופעים',
        'ממוצע בטחון',
        'בטחון מינימום',
        'בטחון מקסימום',
        'מדיה',
        'טווח תאריכים',
        'פרויקטים',
      ]
      rows = data.summary.map((row) => [
        row.species_hebrew,
        row.species_english,
        row.project_count,
        row.total_occurrences,
        row.avg_confidence,
        row.min_confidence,
        row.max_confidence,
        row.media_items,
        row.date_range,
        row.project_names.join('; '),
      ])
    }

    // Use semicolon delimiter for Excel/Sheets compatibility in Hebrew locale
    const headerLine = headers.map((h) => `"${h}"`).join(';')
    const content =
      headerLine + '\n' + rows.map((row) => row.map((cell) => `"${cell}"`).join(';')).join('\n')

    const blob = new Blob(['\ufeff' + content], { type: 'text/csv;charset=utf-8;' })
    const link = document.createElement('a')
    const url = URL.createObjectURL(blob)
    link.setAttribute('href', url)
    link.setAttribute('download', `summary_${type}_${new Date().toISOString().split('T')[0]}.csv`)
    link.style.visibility = 'hidden'
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
  }

  return (
    <div className="summary-panel">
      <div className="summary-selector">
        <h3>בחר פרויקטים</h3>
        <div className="selector-actions">
          <button onClick={selectAll}>בחר הכל</button>
          <button onClick={clearAll}>בטל בחירה</button>
        </div>
        <div className="project-list">
          {projects.map((p) => (
            <label key={p.id}>
              <input
                type="checkbox"
                checked={selectedIds.has(p.id)}
                onChange={() => toggleProject(p.id)}
              />
              {p.name}
            </label>
          ))}
        </div>
        <button onClick={handleGenerate} disabled={loading || selectedIds.size === 0} className="generate-btn">
          {loading ? 'טוען...' : 'צור דוח'}
        </button>
        {error && <div className="error-message">{error}</div>}
      </div>

      {data && (
        <div className="summary-content">
          <div className="tabs">
            <button
              className={`tab ${activeTab === 'details' ? 'active' : ''}`}
              onClick={() => setActiveTab('details')}
            >
              ממצאים מפורטים ({data.details.length})
            </button>
            <button
              className={`tab ${activeTab === 'summary' ? 'active' : ''}`}
              onClick={() => setActiveTab('summary')}
            >
              סיכום סטטיסטי ({data.summary.length})
            </button>
          </div>

          {activeTab === 'details' && (
            <div className="table-section">
              <div className="table-actions">
                <button onClick={() => exportCSV('details')}>ייצוא ל-CSV</button>
              </div>
              <div className="table-wrapper">
                <table className="summary-table">
                  <thead>
                    <tr>
                      <th>סוג - עברית</th>
                      <th>סוג - אנגלית</th>
                      <th>בטחון</th>
                      <th>שם קובץ</th>
                      <th>סוג קובץ</th>
                      <th>זמן גילוי</th>
                      <th>פרויקט</th>
                      <th>משך זמן</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.details.map((row, idx) => (
                      <tr key={idx}>
                        <td>{row.species_hebrew}</td>
                        <td>{row.species_english}</td>
                        <td>{row.confidence.toFixed(1)}%</td>
                        <td>{row.media_name}</td>
                        <td>{row.media_type}</td>
                        <td>{row.detection_time}</td>
                        <td>{row.project}</td>
                        <td>{row.duration || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'summary' && (
            <div className="table-section">
              <div className="table-actions">
                <button onClick={() => exportCSV('summary')}>ייצוא ל-CSV</button>
              </div>
              <div className="table-wrapper">
                <table className="summary-table">
                  <thead>
                    <tr>
                      <th>סוג - עברית</th>
                      <th>סוג - אנגלית</th>
                      <th>מס' פרויקטים</th>
                      <th>סה"כ מופעים</th>
                      <th>בטחון ממוצע</th>
                      <th>בטחון מינימום</th>
                      <th>בטחון מקסימום</th>
                      <th>מדיה</th>
                      <th>טווח תאריכים</th>
                      <th>פרויקטים</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.summary.map((row, idx) => (
                      <tr key={idx}>
                        <td>{row.species_hebrew}</td>
                        <td>{row.species_english}</td>
                        <td>{row.project_count}</td>
                        <td>{row.total_occurrences}</td>
                        <td>{row.avg_confidence.toFixed(1)}%</td>
                        <td>{row.min_confidence.toFixed(1)}%</td>
                        <td>{row.max_confidence.toFixed(1)}%</td>
                        <td>{row.media_items}</td>
                        <td>{row.date_range}</td>
                        <td>{row.project_names.join(', ')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
