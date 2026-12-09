import { type KeyboardEvent, useEffect, useId, useState } from "react";
import { geocode } from "../api";
import type { Place } from "../types";

export interface PlaceFieldValue {
  text: string;
  place: Place | null;
}

interface Props {
  label: string;
  value: PlaceFieldValue;
  placeholder?: string;
  onChange: (value: PlaceFieldValue) => void;
}

export function PlaceInput({ label, value, placeholder, onChange }: Props) {
  const inputId = useId();
  const listId = `${inputId}-list`;
  const [result, setResult] = useState<{ query: string; places: Place[] } | null>(null);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);

  const query = value.text.trim();
  const hasPlace = value.place !== null;

  useEffect(() => {
    if (hasPlace || query.length < 3) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      geocode(query, controller.signal)
        .then((places) => {
          setResult({ query, places });
          setActive(-1);
        })
        .catch(() => {
          // no suggestions: the typed text is still sent to the server as-is
        });
    }, 300);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query, hasPlace]);

  const visible =
    open && !hasPlace && result !== null && result.query === query ? result.places : [];

  function choose(place: Place) {
    onChange({ text: place.label, place });
    setOpen(false);
    setActive(-1);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (visible.length === 0) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((index) => (index + 1) % visible.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((index) => (index <= 0 ? visible.length - 1 : index - 1));
    } else if (event.key === "Enter" && active >= 0) {
      event.preventDefault();
      choose(visible[active]);
    } else if (event.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div className="field">
      <label htmlFor={inputId}>{label}</label>
      <input
        id={inputId}
        type="text"
        role="combobox"
        aria-expanded={visible.length > 0}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
        autoComplete="off"
        value={value.text}
        placeholder={placeholder}
        onChange={(event) => {
          onChange({ text: event.target.value, place: null });
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={handleKeyDown}
      />
      {visible.length > 0 && (
        <ul id={listId} role="listbox" className="suggestions">
          {visible.map((place, index) => (
            <li
              key={`${index}-${place.label}`}
              id={`${listId}-${index}`}
              role="option"
              aria-selected={index === active}
              className={index === active ? "active" : ""}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => choose(place)}
            >
              {place.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}