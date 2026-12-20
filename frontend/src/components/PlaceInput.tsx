import { useEffect, useId, useRef, useState } from "react";
import { searchPlaces } from "../api";
import type { Place } from "../types";

interface Props {
  label: string;
  value: Place | null;
  text: string;
  onText: (text: string) => void;
  onSelect: (place: Place) => void;
  placeholder?: string;
}

/** Search-as-you-type place field (debounced, cancels stale requests). */
export function PlaceInput({ label, value, text, onText, onSelect, placeholder }: Props) {
  const id = useId();
  const [results, setResults] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [loading, setLoading] = useState(false);
  const skipNext = useRef(false);

  useEffect(() => {
    if (skipNext.current) {
      skipNext.current = false;
      return;
    }
    const q = text.trim();
    if (q.length < 2 || (value && value.label === text)) return;
    const ctrl = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      searchPlaces(q, ctrl.signal)
        .then((r) => {
          setResults(r);
          setActive(0);
          setOpen(true);
        })
        .catch(() => setResults([]))
        .finally(() => setLoading(false));
    }, 300);
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, [text, value]);

  // Stale suggestions are hidden as soon as the text no longer needs them.
  const showList = open && results.length > 0 && text.trim().length >= 2 && !(value && value.label === text);

  const choose = (p: Place) => {
    skipNext.current = true;
    onSelect(p);
    setOpen(false);
    setResults([]);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (!showList) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((a) => (a + 1) % results.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => (a - 1 + results.length) % results.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      choose(results[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div className="field place-field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        autoComplete="off"
        role="combobox"
        aria-expanded={showList}
        aria-controls={`${id}-list`}
        value={text}
        placeholder={placeholder}
        onChange={(e) => onText(e.target.value)}
        onFocus={() => results.length && setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={onKeyDown}
      />
      {loading && <span className="field-spinner" aria-hidden />}
      {showList && (
        <ul className="suggestions" id={`${id}-list`} role="listbox">
          {results.map((p, i) => (
            <li
              key={`${p.label}-${i}`}
              role="option"
              aria-selected={i === active}
              className={i === active ? "active" : ""}
              onMouseDown={(e) => {
                e.preventDefault();
                choose(p);
              }}
            >
              {p.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
