
import { useState } from 'react'

function Reports() {
  const [email, setEmail] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [serviceId, setServiceId] = useState('')

  const [statistics, setStatistics] = useState(null)
  const [customers, setCustomers] = useState([])
  const [services, setServices] = useState([])

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Builds the query parameters used by the reporting endpoints
  function getParams() {
    const params = new URLSearchParams()
    params.append('email', email)

    if (dateFrom) params.append('date_from', dateFrom)
    if (dateTo) params.append('date_to', dateTo)
    if (serviceId) params.append('service_id', serviceId)

    return params.toString()
  }

  // Loads all three reports
  async function loadReports() {
    if (!email.trim()) {
      setError('Enter an administrator email address.')
      return
    }

    if (dateFrom && dateTo && dateFrom > dateTo) {
      setError('The start date cannot be after the end date.')
      return
    }

    setLoading(true)
    setError('')

    try {
      const params = getParams()

      const [statsResponse, customersResponse, servicesResponse] =
        await Promise.all([
          fetch(`/api/reports/statistics?${params}`),
          fetch(`/api/reports/customers?${params}`),
          fetch(`/api/reports/services?${params}`)
        ])

      if (!statsResponse.ok || !customersResponse.ok || !servicesResponse.ok) {
        throw new Error('Could not load reports. Check administrator access and try again.')
      }

      const statsData = await statsResponse.json()
      const customersData = await customersResponse.json()
      const servicesData = await servicesResponse.json()

      setStatistics(statsData)
      setCustomers(customersData)
      setServices(servicesData)

    } catch (error) {
      setError(error.message)
    } finally {
      setLoading(false)
    }
  }

  // Downloads a selected report as a PDF file
  async function exportPDF(reportType) {
    if (!email.trim()) {
      setError('Enter an administrator email address first.')
      return
    }

    try {
      setError('')

      const params = new URLSearchParams(getParams())
      params.append('report_type', reportType)

      const response = await fetch(`/api/reports/export?${params.toString()}`)

      if (!response.ok) {
        throw new Error('Could not export report.')
      }

      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)

      const link = document.createElement('a')
      link.href = url
      link.download = `${reportType}_report.pdf`
      link.click()

      window.URL.revokeObjectURL(url)

    } catch (error) {
      setError(error.message)
    }
  }

  return (
    <div>
      <h1 className="text-3xl font-bold">Reporting</h1>
      <p className="mt-2 text-slate-600">
        View queue statistics, customer history, and service activity.
      </p>

      {/* Report filters */}
      <div className="mt-6 border border-slate-200 bg-white p-5">
        <h2 className="text-xl font-semibold">Report Filters</h2>

        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div>
            <label className="block font-medium">Administrator Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@example.com"
              className="mt-1 w-full border border-slate-300 p-2"
            />
          </div>

          <div>
            <label className="block font-medium">Service ID (optional)</label>
            <input
              type="number"
              min="1"
              value={serviceId}
              onChange={(e) => setServiceId(e.target.value)}
              placeholder="All services"
              className="mt-1 w-full border border-slate-300 p-2"
            />
          </div>

          <div>
            <label className="block font-medium">Start Date</label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="mt-1 w-full border border-slate-300 p-2"
            />
          </div>

          <div>
            <label className="block font-medium">End Date</label>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="mt-1 w-full border border-slate-300 p-2"
            />
          </div>
        </div>

        <button
          onClick={loadReports}
          disabled={loading}
          className="mt-5 bg-blue-600 px-4 py-2 text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {loading ? 'Loading Reports...' : 'Generate Reports'}
        </button>

        {error && (
          <p className="mt-4 text-red-600">{error}</p>
        )}
      </div>

      {/* Queue statistics */}
      {statistics && (
        <div className="mt-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-2xl font-semibold">Queue Statistics</h2>
            <button
              onClick={() => exportPDF('statistics')}
              className="border border-slate-300 px-3 py-2 hover:bg-slate-100"
            >
              Export PDF
            </button>
          </div>

          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              ['Total Entries', statistics.total_entries],
              ['Users Served', statistics.users_served],
              ['Currently Waiting', statistics.currently_waiting],
              ['Canceled Entries', statistics.canceled_entries],
              [
                'Average Wait',
                statistics.average_wait_minutes == null
                  ? 'N/A'
                  : `${Number(statistics.average_wait_minutes).toFixed(2)} minutes`
              ]
            ].map(([label, value]) => (
              <div key={label} className="border border-slate-200 bg-white p-4">
                <p className="text-sm text-slate-500">{label}</p>
                <p className="mt-2 text-2xl font-semibold">{value}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Customer history */}
      {statistics && (
        <div className="mt-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-2xl font-semibold">Customer History</h2>
            <button
              onClick={() => exportPDF('customers')}
              className="border border-slate-300 px-3 py-2 hover:bg-slate-100"
            >
              Export PDF
            </button>
          </div>

          <div className="mt-4 overflow-x-auto border border-slate-200 bg-white">
            <table className="w-full text-left">
              <thead className="bg-slate-100">
                <tr>
                  <th className="p-3">Customer</th>
                  <th className="p-3">Service</th>
                  <th className="p-3">Outcome</th>
                  <th className="p-3">Date</th>
                </tr>
              </thead>
              <tbody>
                {customers.map((customer, index) => (
                  <tr key={index} className="border-t border-slate-200">
                    <td className="p-3">
                      {customer.full_name || customer.email}
                    </td>
                    <td className="p-3">{customer.service_name}</td>
                    <td className="p-3">{customer.outcome}</td>
                    <td className="p-3">
                      {new Date(customer.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}

                {customers.length === 0 && (
                  <tr>
                    <td colSpan="4" className="p-4 text-center text-slate-500">
                      No customer history found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Service activity */}
      {statistics && (
        <div className="mt-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-2xl font-semibold">Service Activity</h2>
            <button
              onClick={() => exportPDF('services')}
              className="border border-slate-300 px-3 py-2 hover:bg-slate-100"
            >
              Export PDF
            </button>
          </div>

          <div className="mt-4 overflow-x-auto border border-slate-200 bg-white">
            <table className="w-full text-left">
              <thead className="bg-slate-100">
                <tr>
                  <th className="p-3">Service</th>
                  <th className="p-3">Total Entries</th>
                  <th className="p-3">Served</th>
                  <th className="p-3">Waiting</th>
                  <th className="p-3">Canceled</th>
                  <th className="p-3">Avg. Wait (min)</th>
                </tr>
              </thead>
              <tbody>
                {services.map((service) => (
                  <tr key={service.service_id} className="border-t border-slate-200">
                    <td className="p-3">{service.name}</td>
                    <td className="p-3">{service.total_entries}</td>
                    <td className="p-3">{service.users_served}</td>
                    <td className="p-3">{service.currently_waiting}</td>
                    <td className="p-3">{service.canceled_entries}</td>
                    <td className="p-3">
                      {service.average_wait_minutes == null
                        ? 'N/A'
                        : Number(service.average_wait_minutes).toFixed(2)}
                    </td>
                  </tr>
                ))}

                {services.length === 0 && (
                  <tr>
                    <td colSpan="6" className="p-4 text-center text-slate-500">
                      No service activity found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

export default Reports
