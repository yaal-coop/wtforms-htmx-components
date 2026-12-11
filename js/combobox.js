/* Keyboard navigation for the combobox, per the ARIA 1.2 combobox pattern.
 * Handlers sit on the document, so they keep working after htmx swaps.
 * [data-combobox] marks the element that holds the parts of a combobox.
 * Each option is a submit button with role="option". */
(function () {
  const ROOT = "[data-combobox]";
  const OPTION = '[role="option"]';

  function optionButtons(root) {
    return Array.from(root.querySelectorAll(OPTION));
  }

  document.addEventListener("keydown", function (e) {
    const target = e.target;

    // Arrows in the input focus the first or last option, or move from the
    // hovered one. Reopen first: a hidden element cannot take focus.
    if (
      target.matches?.('[role="combobox"]') &&
      (e.key === "ArrowDown" || e.key === "ArrowUp")
    ) {
      const root = target.closest(ROOT);
      if (!root) return;
      delete root.dataset.comboboxClosed;
      const buttons = optionButtons(root);
      if (!buttons.length) return;
      e.preventDefault();
      const hovered = root.querySelector(`${OPTION}:hover`);
      const len = buttons.length;
      let nextIdx;
      if (e.key === "ArrowDown") {
        const startIdx = hovered ? buttons.indexOf(hovered) : -1;
        nextIdx = (startIdx + 1) % len;
      } else {
        const startIdx = hovered ? buttons.indexOf(hovered) : len;
        nextIdx = (startIdx - 1 + len) % len;
      }
      buttons[nextIdx].focus();
      return;
    }

    // Arrow keys / Home / End on an option button
    if (target.matches?.(OPTION)) {
      const root = target.closest(ROOT);
      if (!root) return;
      const buttons = optionButtons(root);
      const idx = buttons.indexOf(target);

      if (e.key === "ArrowDown") {
        e.preventDefault();
        buttons[(idx + 1) % buttons.length].focus();
        return;
      }

      if (e.key === "ArrowUp") {
        e.preventDefault();
        // From the first option, go back to the input.
        if (idx === 0) {
          root.querySelector('[role="combobox"]')?.focus();
        } else {
          buttons[idx - 1].focus();
        }
        return;
      }

      if (e.key === "Home") {
        e.preventDefault();
        buttons[0].focus();
        return;
      }

      if (e.key === "End") {
        e.preventDefault();
        buttons[buttons.length - 1].focus();
        return;
      }
    }

    // Backspace in an empty query removes the last chip (if any).
    if (
      e.key === "Backspace" &&
      target.matches?.('[role="combobox"]') &&
      target.value === ""
    ) {
      const root = target.closest(ROOT);
      if (!root) return;
      const removes = root.querySelectorAll(
        "[data-combobox-chip] [data-combobox-remove]",
      );
      if (!removes.length) return;
      e.preventDefault();
      removes[removes.length - 1].click();
      return;
    }

    // Enter in the input picks the first option. Otherwise the browser
    // would click the first button of the form, which can be a chip's ×.
    // A closed listbox has no option to pick.
    if (e.key === "Enter" && target.matches?.('[role="combobox"]')) {
      const root = target.closest(ROOT);
      if (!root) return;
      e.preventDefault();
      if (root.dataset.comboboxClosed) return;
      const buttons = optionButtons(root);
      if (buttons.length) {
        buttons[0].click();
      }
      return;
    }

    // Escape closes the listbox and keeps the focus on the input.
    // data-combobox-closed lets CSS hide the listbox despite :focus-within.
    if (e.key === "Escape" && target.closest?.(ROOT)) {
      const root = target.closest(ROOT);
      e.preventDefault();
      // Focus before setting the flag, so the focus events cannot clear it.
      root.querySelector('[role="combobox"]')?.focus();
      root.dataset.comboboxClosed = "true";
    }
  });

  // Typing reopens the listbox. So does a click on the input.
  function clearClosedState(e) {
    const root = e.target.closest?.(ROOT);
    if (root && root.dataset.comboboxClosed) {
      delete root.dataset.comboboxClosed;
    }
  }
  document.addEventListener("input", clearClosedState);
  document.addEventListener("click", function (e) {
    if (e.target.matches?.('[role="combobox"]')) clearClosedState(e);
  });

  // Focus that comes from outside the combobox reopens the listbox. Focus
  // that moves inside it does not: in Firefox, the Escape handler's
  // refocus would clear the flag it sets.
  document.addEventListener("focusin", function (e) {
    const root = e.target.closest?.(ROOT);
    if (!root) return;
    if (e.relatedTarget?.closest?.(ROOT) === root) return;
    clearClosedState(e);
  });

  // Keep the focus in the input when the user presses an option. Safari does
  // not focus a clicked button: without this, the input would lose the focus
  // to nothing, the listbox would close, and the click would miss the option.
  document.addEventListener("mousedown", function (e) {
    if (e.target.closest?.(OPTION)?.closest(ROOT)) e.preventDefault();
  });

  // A click in [data-combobox-field], such as a chip or the space around the
  // input, focuses the input. Buttons, inputs and links keep their own click.
  document.addEventListener("click", function (e) {
    const field = e.target.closest?.("[data-combobox-field]");
    if (!field || e.target.closest("button, input, a")) return;
    const root = field.closest(ROOT);
    if (!root) return;
    delete root.dataset.comboboxClosed;
    root.querySelector('[role="combobox"]')?.focus();
  });

  // Leaving a single combobox puts the label of its value back in the
  // input, over text typed but not picked. The value element of the
  // single combobox holds the label in data-combobox-label.
  function restoreLabel(root) {
    const input = root.querySelector('[role="combobox"]');
    const label = root.querySelector("[data-combobox-label]")?.dataset.comboboxLabel;
    if (!input || label === undefined || !input.value.trim()) return;
    input.value = label;
  }

  // Only a move to another field restores the label. A window switch has
  // no relatedTarget, and a submit button posts the typed text, so that
  // the server can reject it.
  function movesToAnotherField(e) {
    const next = e.relatedTarget;
    return !!next && next.type !== "submit" && next.type !== "image";
  }

  // Moving the focus out of the combobox closes the listbox.
  document.addEventListener("focusout", function (e) {
    const root = e.target.closest?.(ROOT);
    if (!root) return;
    if (e.relatedTarget?.closest?.(ROOT) === root) return;
    root.dataset.comboboxClosed = "true";
    if (movesToAnotherField(e)) restoreLabel(root);
  });

  // When an option has the focus, hovering another option moves the focus
  // to it. Hovering never takes the focus from the input.
  document.addEventListener("mouseover", function (e) {
    const btn = e.target.closest?.(OPTION);
    if (!btn) return;
    if (!btn.closest(ROOT)) return;
    const active = document.activeElement;
    if (!active?.matches?.(OPTION)) return;
    if (active === btn) return;
    btn.focus({ preventScroll: true });
  });

  if (!window.htmx) return;

  // A value added or removed dispatches combobox:change on the root, so
  // other fields can listen to the combobox. The first pass on a root only
  // records its values: a page load or a history restore is no change.
  const knownValues = new WeakMap();

  function valuesOf(root) {
    return Array.from(root.querySelectorAll('input[type="hidden"]'), (input) =>
      input.disabled ? null : [input.name, input.value],
    ).filter(Boolean);
  }

  function checkValues(root) {
    const values = valuesOf(root);
    const signature = JSON.stringify(values);
    const known = knownValues.get(root);
    knownValues.set(root, signature);
    if (known === undefined || known === signature) return;
    // Let htmx finish the swap before the listeners send their request.
    setTimeout(function () {
      root.dispatchEvent(
        new CustomEvent("combobox:change", { bubbles: true, detail: { values } }),
      );
    });
  }

  // Record the roots already there, in case htmx loaded the page before
  // this script ran.
  document.querySelectorAll(ROOT).forEach(checkValues);
  htmx.onLoad(function (elt) {
    const roots = new Set(elt.querySelectorAll?.(ROOT) || []);
    const closest = elt.closest?.(ROOT);
    if (closest) roots.add(closest);
    roots.forEach(checkValues);
  });

  // Browsers ignore autofocus on swapped content: apply it after a pick.
  // The caret goes after the label of the picked value.
  htmx.onLoad(function (elt) {
    const inputs = elt.matches?.('[role="combobox"][autofocus]')
      ? [elt]
      : Array.from(elt.querySelectorAll?.('[role="combobox"][autofocus]') || []);
    if (inputs.length === 0) return;
    const root = inputs[0].closest(ROOT);
    if (root && root.dataset.comboboxClosed) {
      delete root.dataset.comboboxClosed;
    }
    const input = inputs[0];
    input.focus();
    input.setSelectionRange(input.value.length, input.value.length);
  });
})();
