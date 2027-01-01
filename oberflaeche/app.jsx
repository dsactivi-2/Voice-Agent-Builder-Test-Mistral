import React, { useId, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { createReportReader } from './report-reader.mjs';

function ReportInput({ label, onReport }) {
  const [read] = useState(createReportReader);
  const [message, setMessage] = useState('');
  const messageId = useId();
  function select(event) {
    read(event.target.files[0], (report, error) => {
      setMessage(error);
      onReport(report);
    });
  }
  return <div>
    <label>{label}<input type="file" accept=".json,application/json" onChange={select}
      aria-describedby={message ? messageId : undefined} /></label>
    {message && <p role="alert" id={messageId}>{message}</p>}
  </div>;
}

function CompareReports() {
  const [reports, setReports] = useState([null, null]);
  const [showAll, setShowAll] = useState(false);
  const [first, second] = reports;
  const keys = Array.from(new Set([...Object.keys(first?.data || {}), ...Object.keys(second?.data || {})]));
  const visible = keys.filter(key => showAll || !first || !second || first.data[key] !== second.data[key]);
  return <section>
    <h2>Prüfberichte vergleichen</h2>
    <p>Öffne zwei lokale JSON-Berichte derselben Prüfung. Beide Dateien bleiben im Browser.</p>
    <div className="files">{['Bisheriger Bericht', 'Neuer Bericht'].map((label, index) =>
      <ReportInput key={label} label={label}
        onReport={report => setReports(previous => previous.map((old, i) => i === index ? report : old))} />)}</div>
    {first && second && <label className="toggle"><input type="checkbox" checked={showAll} onChange={e => setShowAll(e.target.checked)} /> Gleiche Werte anzeigen</label>}
    {(first || second) && <div className="table"><table><thead><tr><th>Prüffeld</th><th>{first?.name || 'Bisher'}</th><th>{second?.name || 'Neu'}</th></tr></thead>
      <tbody>{visible.map(key => <tr key={key}><th>{key}</th><td>{first?.data[key] ?? '–'}</td><td>{second?.data[key] ?? '–'}</td></tr>)}</tbody></table>
      {!visible.length && <p>Die beiden Berichte haben dieselben Werte.</p>}</div>}
  </section>;
}

function App() {
  const [page, setPage] = useState('Module');
  const sections = {
    Module: { title: 'Module der Sprachvorlage', key: 'module' },
    Anbindungen: { title: 'Anbindungen und Rechte', key: 'anbindungen' },
    Prüfwerkzeuge: { title: 'Prüfwerkzeuge im Terminal', key: 'pruefwerkzeuge' },
  };
  const catalog = window.voiceBuilderCatalog;
  return <>
    <header><p>Codex · Entwicklungsprofil</p><h1>Voice Agent Builder</h1></header>
    <nav aria-label="Bereiche">{[...Object.keys(sections), 'Prüfberichte'].map(name => <button key={name} aria-pressed={name === page} onClick={() => setPage(name)}>{name}</button>)}</nav>
    {page === 'Prüfberichte' ? <CompareReports /> : !catalog ? <p role="alert">Öffne die Ansicht aus der ausgepackten Profil-ZIP. Dort liegt der Katalog dieser Version.</p> :
      <section><h2>{sections[page].title}</h2>
        <dl>{Object.entries(catalog[sections[page].key]).map(([name, value]) =>
          <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl></section>}
  </>;
}

createRoot(document.getElementById('root')).render(<App />);
