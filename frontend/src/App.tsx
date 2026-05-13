export default function App() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
          <h1 className="text-xl font-semibold">Language Learning Companion</h1>
          <span className="text-sm text-slate-500">Spanish · A1</span>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-6 py-10 grid grid-cols-1 md:grid-cols-3 gap-6">
        <section className="md:col-span-2 bg-white rounded-xl border border-slate-200 p-6">
          <h2 className="text-lg font-medium mb-2">Lesson</h2>
          <p className="text-slate-500 text-sm">Content agent output will appear here.</p>
        </section>

        <aside className="bg-white rounded-xl border border-slate-200 p-6">
          <h2 className="text-lg font-medium mb-2">Progress</h2>
          <p className="text-slate-500 text-sm">SRS state &amp; next topic.</p>
        </aside>
      </main>
    </div>
  );
}
