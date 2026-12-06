type Props = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  disabled?: boolean;
};

export function Field({ label, value, onChange, type = "text", disabled = false }: Props) {
  return (
    <label>
      {label}
      <input type={type} value={value} disabled={disabled} required onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}