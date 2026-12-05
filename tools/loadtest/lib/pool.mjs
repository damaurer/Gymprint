/** Führt `task` für alle Elemente aus, höchstens `limit` gleichzeitig; Fehler werden gesammelt, nicht geworfen. */
export async function pool(items, limit, task) {
  const errors = [];
  let next = 0;
  const worker = async () => {
    while (next < items.length) {
      const item = items[next++];
      try {
        await task(item);
      } catch (error) {
        errors.push({ item, error });
      }
    }
  };
  await Promise.all(Array.from({ length: Math.max(1, Math.min(limit, items.length)) }, worker));
  return errors;
}
