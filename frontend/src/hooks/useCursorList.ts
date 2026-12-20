import { useCallback, useEffect, useRef, useState } from "react";
import type { ApiResult } from "../api/result";

export type Page<T> = { items: T[]; next_cursor: string | null };
type FetchPage<T> = (cursor: string | null) => Promise<ApiResult<Page<T>>>;

// A list that is loaded page by page with a cursor (GEN-09): the first page at once, the next page when the user
// presses "More", and no more button when next_cursor is empty. Not one big request and not page numbers.
//   fetchPage   gives the page after a cursor (null = the first page); keep it stable with useCallback
//   reloadKey   a new value loads the first page again
export function useCursorList<T>(fetchPage: FetchPage<T>, reloadKey: unknown, onExpired: () => void) {
  const [items, setItems] = useState<T[] | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const generation = useRef(0); // an answer of an older load must not change the list

  useEffect(() => {
    const mine = ++generation.current;
    fetchPage(null).then((answer) => {
      if (mine !== generation.current) {
        return;
      }
      if (answer.kind === "expired") {
        onExpired();
      } else if (answer.kind === "ok") {
        setItems(answer.value.items);
        setCursor(answer.value.next_cursor);
        setError(null);
      } else {
        setError(answer.kind === "refused" ? answer.problem.detail : answer.reason);
      }
    });
    return () => {
      generation.current++;
    };
  }, [fetchPage, reloadKey, onExpired]);

  const loadMore = useCallback(async () => {
    if (cursor === null || loadingMore) {
      return;
    }
    const mine = generation.current;
    setLoadingMore(true);
    const answer = await fetchPage(cursor);
    setLoadingMore(false);
    if (mine !== generation.current) {
      return;
    }
    if (answer.kind === "expired") {
      onExpired();
    } else if (answer.kind === "ok") {
      setItems((before) => [...(before ?? []), ...answer.value.items]);
      setCursor(answer.value.next_cursor);
      setError(null);
    } else {
      setError(answer.kind === "refused" ? answer.problem.detail : answer.reason);
    }
  }, [cursor, loadingMore, fetchPage, onExpired]);

  return { items, error, hasMore: cursor !== null, loadingMore, loadMore };
}
