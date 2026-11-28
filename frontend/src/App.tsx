
import { useEffect, useState } from "react";

export default function App() {
  const [msg, setMsg] = useState("Checking backend...");

  useEffect(() => {
    fetch("/health")
      .then(async (r) => {
        const text = await r.text();

        if (!r.ok) {
          throw new Error("HTTP " + r.status + ": " + text);
        }

        const d = JSON.parse(text);
        setMsg("Backend says: " + (d.status ?? text));
      })
      .catch((e) => {
        setMsg("Backend not reachable: " + String(e));
      });
  }, []);

  return (
    <main className="min-h-screen bg-white p-8">
      <h1 className="text-3xl font-bold text-blue-700">
        TenderLens
      </h1>

      <p className="mt-4 text-lg text-gray-700">
        {msg}
      </p>
    </main>
  );
}
