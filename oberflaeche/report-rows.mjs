function fieldSegment(key, isArray) {
  if (isArray) return `[${key}]`;
  if (/^[a-zA-Z_$][\w$]*$/.test(key)) return `.${key}`;
  return `[${JSON.stringify(key)}]`;
}

export function reportRows(value, path = '$') {
  const rows = [];
  const pending = [[path, value]];
  while (pending.length) {
    const [currentPath, current] = pending.pop();
    if (current !== null && typeof current === 'object') {
      const entries = Object.entries(current);
      if (entries.length) {
        const indexed = Array.isArray(current);
        for (let i = entries.length - 1; i >= 0; i--) {
          const [key, child] = entries[i];
          pending.push([currentPath + fieldSegment(key, indexed), child]);
        }
        continue;
      }
    }
    rows.push([currentPath, JSON.stringify(current)]);
  }
  return rows;
}
