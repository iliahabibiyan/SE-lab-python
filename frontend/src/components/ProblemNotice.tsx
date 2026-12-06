import type { ProblemInfo } from "../api/problem";

type Props = { problem: ProblemInfo };

// Shows an error answer of the service: its code, its text and the message of each wrong field.
export function ProblemNotice({ problem }: Props) {
  const fieldMessages = Object.entries(problem.fields);
  return (
    <div className="notice notice-refused" role="alert">
      <p>
        <strong>{problem.code}</strong>: {problem.detail}
      </p>
      {fieldMessages.length > 0 && (
        <ul>
          {fieldMessages.map(([field, message]) => (
            <li key={field}>
              {field}: {message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}