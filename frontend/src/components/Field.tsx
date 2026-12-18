type Props = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  disabled?: boolean;
  autoComplete?: string; // what a browser or a password manager may fill in
};

export function Field({ label, value, onChange, type = "text", disabled = false, autoComplete }: Props) {
  return (
    <label>
      {label}
      <input
        type={type}
        value={value}
        disabled={disabled}
        autoComplete={autoComplete}
        required
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}
