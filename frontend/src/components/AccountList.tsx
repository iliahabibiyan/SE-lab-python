import { useCallback, useState } from "react";
import type { Account } from "../api/accounts";
import { findAccountsPage } from "../api/management";
import { useCursorList } from "../hooks/useCursorList";
import { AccountDetails } from "./AccountDetails";
import { AccountRows } from "./AccountRows";
import { OwnAccountStatus } from "./OwnAccountStatus";

const PAGE_SIZE = 20;

type Props = { token: string; userId: string; refreshKey: number; onSessionExpired: () => void };

export function AccountList({ token, userId, refreshKey, onSessionExpired }: Props) {
  const [selected, setSelected] = useState<Account | null>(null);
  const fetchPage = useCallback((cursor: string | null) => findAccountsPage(token, { userId }, cursor, PAGE_SIZE), [token, userId]);
  const { items, error, hasMore, loadingMore, loadMore, replaceItem } = useCursorList(
    fetchPage,
    refreshKey,
    onSessionExpired,
  );

  function changed(account: Account) {
    replaceItem((item) => item.id === account.id, account);
    setSelected(account);
  }

  return (
    <section className="card">
      <h2>My accounts</h2>
      {items === null && error === null && <p>Loading...</p>}
      {error !== null && <p className="notice notice-unknown">Could not load the accounts: {error}</p>}
      {items !== null && items.length === 0 && <p>No accounts yet.</p>}
      {items !== null && items.length > 0 && <AccountRows accounts={items} onSelect={setSelected} />}
      {hasMore && (
        <div className="actions">
          <button type="button" className="secondary" disabled={loadingMore} onClick={() => void loadMore()}>
            {loadingMore ? "Loading..." : "More"}
          </button>
        </div>
      )}
      {selected && <AccountDetails key={selected.id} token={token} account={selected} onSessionExpired={onSessionExpired} />}
      {selected && (
        <OwnAccountStatus
          key={`status-${selected.id}`}
          token={token}
          account={selected}
          onChanged={changed}
          onSessionExpired={onSessionExpired}
        />
      )}
    </section>
  );
}
