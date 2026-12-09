import type { Account } from "../api/accounts";
import { StatusBadge } from "./StatusBadge";

type Props = { accounts: Account[]; onSelect?: (account: Account) => void };

export function AccountRows({ accounts, onSelect }: Props) {
  return (
    <table>
      <thead>
        <tr>
          <th>Sheba number</th>
          <th>Type</th>
          <th>Status</th>
          {onSelect && <th />}
        </tr>
      </thead>
      <tbody>
        {accounts.map((account) => (
          <tr key={account.id}>
            <td>{account.sheba_number}</td>
            <td>{account.account_type}</td>
            <td>
              <StatusBadge status={account.status} />
            </td>
            {onSelect && (
              <td>
                <button type="button" onClick={() => onSelect(account)}>
                  Details
                </button>
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}