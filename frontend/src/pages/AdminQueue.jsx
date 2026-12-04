import { useEffect, useState } from "react";

async function getActiveQueue(serviceId) {
  const response = await fetch(
    `/api/queues/services/${encodeURIComponent(serviceId)}/active`,
  );
  const data = await response.json();

  if (response.status === 404) {
    return null;
  }

  if (!response.ok) {
    throw new Error(
      Array.isArray(data.detail)
        ? data.detail.map((item) => item.msg).join(", ")
        : data.detail || "Could not load queue status.",
    );
  }

  return data;
}

// The backend tells us how it worked out each wait time:
// "historical" = from how fast customers were really served recently,
// anything else = from the service's expected time per person (the fallback).
function waitBasisText(basis) {
  if (basis === "historical") {
    return "based on recent queue activity";
  }
  return "based on the service's expected time";
}

function AdminQueue() {
  const adminEmail = JSON.parse(localStorage.getItem("user") || "null")?.email;
  const [services, setServices] = useState([]);
  const [selectedServiceId, setSelectedServiceId] = useState("");
  const [queue, setQueue] = useState([]);
  const [activeQueue, setActiveQueue] = useState(null);
  const [loadingServices, setLoadingServices] = useState(true);
  const [loadingQueue, setLoadingQueue] = useState(false);
  const [serving, setServing] = useState(false);
  const [managingQueueRecord, setManagingQueueRecord] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let isActive = true;

    async function loadServices() {
      try {
        const response = await fetch("/api/services/");
        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.detail || "Could not load services.");
        }

        if (isActive) {
          setServices(data);
          setSelectedServiceId(data.length ? String(data[0].id) : "");
        }
      } catch (err) {
        if (isActive) {
          setError(err.message || "Could not connect to the backend.");
        }
      } finally {
        if (isActive) {
          setLoadingServices(false);
        }
      }
    }

    loadServices();
    return () => {
      isActive = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedServiceId) return;

    let isActive = true;

    async function loadActiveQueue() {
      try {
        const record = await getActiveQueue(selectedServiceId);
        if (isActive) {
          setActiveQueue(record);
        }
      } catch (err) {
        if (isActive) {
          setError(err.message || "Could not load queue status.");
        }
      }
    }

    loadActiveQueue();
    return () => {
      isActive = false;
    };
  }, [selectedServiceId]);

  useEffect(() => {
    if (!selectedServiceId || !adminEmail) return;

    let isActive = true;

    async function loadQueue() {
      try {
        setLoadingQueue(true);
        setError("");
        const response = await fetch(
          `/api/queues/${selectedServiceId}/admin?email=${encodeURIComponent(adminEmail)}`,
        );
        const data = await response.json();

        if (!response.ok) {
          throw new Error(
            Array.isArray(data.detail)
              ? data.detail.map((item) => item.msg).join(", ")
              : data.detail || "Could not load the queue.",
          );
        }

        if (isActive) {
          setQueue(data);
        }
      } catch (err) {
        if (isActive) {
          setError(err.message || "Could not connect to the backend.");
        }
      } finally {
        if (isActive) {
          setLoadingQueue(false);
        }
      }
    }

    loadQueue();
    return () => {
      isActive = false;
    };
  }, [selectedServiceId, adminEmail]);

  async function refreshActiveQueue() {
    if (!selectedServiceId) return;

    try {
      setError("");
      setActiveQueue(await getActiveQueue(selectedServiceId));
    } catch (err) {
      setError(err.message || "Could not load queue status.");
    }
  }

  async function openQueueRecord() {
    if (!selectedServiceId) return;

    setManagingQueueRecord(true);
    setError("");
    setNotice("");

    try {
      const response = await fetch(
        `/api/queues/services/${encodeURIComponent(selectedServiceId)}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: adminEmail }),
        },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          Array.isArray(data.detail)
            ? data.detail.map((item) => item.msg).join(", ")
            : data.detail === "Service not found"
              ? "This service was not found in the database. Make sure its database ID matches the selected service."
              : data.detail || "Could not open the queue.",
        );
      }

      setActiveQueue(data);
      setNotice("The service queue is open.");
    } catch (err) {
      setError(err.message || "Could not open the queue.");
    } finally {
      setManagingQueueRecord(false);
    }
  }

  async function closeQueueRecord() {
    if (!activeQueue || !adminEmail) return;

    setManagingQueueRecord(true);
    setError("");
    setNotice("");

    try {
      const response = await fetch(
        `/api/queues/${activeQueue.id}/close`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: adminEmail }),
        },
      );
      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          Array.isArray(data.detail)
            ? data.detail.map((item) => item.msg).join(", ")
            : data.detail || "Could not close the queue.",
        );
      }

      setActiveQueue(null);
      setQueue([]);
      setNotice(`Queue ${data.id} has been closed.`);
    } catch (err) {
      setError(err.message || "Could not close the queue.");
    } finally {
      setManagingQueueRecord(false);
    }
  }

  // Serves or removes one specific person in the queue.
  // action is either "serve" or "remove" (the end of the backend URL).
  async function updatePerson(person, action) {
    if (action === "remove") {
      const sure = window.confirm(`Remove ${person.email} from the queue?`);
      if (!sure) return;
    }

    setServing(true);
    setError("");
    setNotice("");

    try {
      const response = await fetch(
        `/api/queues/${selectedServiceId}/${action}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: adminEmail,
            customer_email: person.email,
          }),
        },
      );
      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Could not update the queue.");
      }

      if (action === "serve") {
        setNotice(`${person.email} is being served.`);
      } else {
        setNotice(`${person.email} was removed from the queue.`);
      }

      // Load the queue again so the list and positions are up to date.
      const queueResponse = await fetch(
        `/api/queues/${selectedServiceId}/admin?email=${encodeURIComponent(adminEmail)}`,
      );
      const updatedQueue = await queueResponse.json();

      if (!queueResponse.ok) {
        throw new Error(updatedQueue.detail || "Could not refresh the queue.");
      }

      setQueue(updatedQueue);
    } catch (err) {
      setError(err.message || "Could not connect to the backend.");
    } finally {
      setServing(false);
    }
  }

  async function serveNext() {
    if (!selectedServiceId || !adminEmail || queue.length === 0) return;

    setServing(true);
    setError("");
    setNotice("");

    try {
      const response = await fetch(
        `/api/queues/${selectedServiceId}/serve-next`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: adminEmail }),
        },
      );
      const served = await response.json();

      if (!response.ok) {
        throw new Error(
          Array.isArray(served.detail)
            ? served.detail.map((item) => item.msg).join(", ")
            : served.detail || "Could not serve the next user.",
        );
      }

      setNotice(`${served.email} is being served.`);

      const queueResponse = await fetch(
        `/api/queues/${selectedServiceId}/admin?email=${encodeURIComponent(adminEmail)}`,
      );
      const updatedQueue = await queueResponse.json();

      if (!queueResponse.ok) {
        throw new Error(
          Array.isArray(updatedQueue.detail)
            ? updatedQueue.detail.map((item) => item.msg).join(", ")
            : updatedQueue.detail || "Could not refresh the queue.",
        );
      }

      setQueue(updatedQueue);
    } catch (err) {
      setError(err.message || "Could not connect to the backend.");
    } finally {
      setServing(false);
    }
  }

  const selectedService = services.find(
    (service) => String(service.id) === selectedServiceId,
  );

  return (
    <main className="mx-auto max-w-2xl p-6">
      <h1 className="text-3xl font-bold text-slate-800">Manage Queues</h1>
      <p className="mt-2 text-slate-600">
        View and serve users waiting for each service.
      </p>

      {loadingServices && <p className="mt-6">Loading services...</p>}
      {error && <p className="mt-4 text-red-600" role="alert">{error}</p>}

      {!loadingServices && services.length === 0 ? (
        <p className="mt-6 text-slate-600">No services are available.</p>
      ) : (
        !loadingServices && (
          <>
            <label
              htmlFor="service"
              className="mt-6 block text-sm font-medium text-slate-700"
            >
              Service
            </label>
            <select
              id="service"
              value={selectedServiceId}
              onChange={(event) => {
                setSelectedServiceId(event.target.value);
                setActiveQueue(null);
                setNotice("");
                setError("");
              }}
              className="mt-2 w-full rounded-md border border-slate-300 bg-white px-3 py-2"
            >
              {services.map((service) => (
                <option key={service.id} value={service.id}>
                  {service.name}
                </option>
              ))}
            </select>

            <section className="mt-6 rounded-lg border border-slate-200 bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-slate-800">
                    Service queue record
                  </h2>
                  {activeQueue?.service_id === Number(selectedServiceId) ? (
                    <p className="mt-1 text-sm text-slate-600">
                      Queue #{activeQueue.id} is open
                      {activeQueue.created_at &&
                        ` · created ${new Date(activeQueue.created_at).toLocaleString()}`}
                    </p>
                  ) : (
                    <p className="mt-1 text-sm text-slate-600">
                      No active queue record for this service.
                    </p>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={refreshActiveQueue}
                    disabled={managingQueueRecord}
                    className="rounded-md border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:text-slate-400"
                  >
                    Refresh status
                  </button>
                  {activeQueue?.service_id === Number(selectedServiceId) ? (
                    <button
                      type="button"
                      onClick={closeQueueRecord}
                      disabled={managingQueueRecord}
                      className="rounded-md bg-red-600 px-3 py-2 text-sm font-medium text-white hover:bg-red-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                    >
                      {managingQueueRecord ? "Closing..." : "Close queue"}
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={openQueueRecord}
                      disabled={managingQueueRecord}
                      className="rounded-md bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                    >
                      {managingQueueRecord ? "Opening..." : "Open queue"}
                    </button>
                  )}
                </div>
              </div>
              <p className="mt-3 text-xs text-slate-500">
                Closing the queue cancels everyone still waiting in it.
              </p>
            </section>

            <section className="mt-6 rounded-lg border border-slate-200 bg-white p-4">
              <div className="flex items-center justify-between gap-4">
                <h2 className="text-xl font-semibold text-slate-800">
                  {selectedService?.name} queue
                </h2>
                <button
                  type="button"
                  onClick={serveNext}
                  disabled={queue.length === 0 || loadingQueue || serving}
                  className="rounded-md bg-blue-600 px-4 py-2 font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                >
                  {serving ? "Serving..." : "Serve next"}
                </button>
              </div>

              {notice && (
                <p className="mt-3 text-sm text-green-700" role="status">
                  {notice}
                </p>
              )}

              {loadingQueue ? (
                <p className="mt-6 text-slate-500">Loading queue...</p>
              ) : queue.length === 0 ? (
                <p className="mt-6 text-slate-500">This queue is empty.</p>
              ) : (
                <ol className="mt-4 divide-y divide-slate-200">
                  {queue.map((person, index) => (
                    <li
                      key={person.id}
                      className="flex items-center justify-between gap-4 py-3"
                    >
                      <div>
                        <span className="mr-3 text-sm text-slate-500">
                          {index + 1}.
                        </span>
                        <span className="font-medium text-slate-800">
                          {person.email}
                        </span>
                        <p className="ml-7 mt-1 text-sm text-slate-500">
                          Priority {person.priority} · estimated wait about{" "}
                          {person.estimated_wait} minutes (
                          {waitBasisText(person.estimated_wait_basis)})
                        </p>
                      </div>
                      <div className="flex shrink-0 gap-2">
                        <button
                          type="button"
                          onClick={() => updatePerson(person, "serve")}
                          disabled={serving}
                          className="rounded-md bg-green-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-green-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                        >
                          Serve
                        </button>
                        <button
                          type="button"
                          onClick={() => updatePerson(person, "remove")}
                          disabled={serving}
                          className="rounded-md border border-red-300 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:text-slate-400"
                        >
                          Remove
                        </button>
                      </div>
                    </li>
                  ))}
                </ol>
              )}
            </section>
          </>
        )
      )}
    </main>
  );
}

export default AdminQueue;
