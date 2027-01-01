/**
 * pagedjs-handler.js
 *
 * Custom Paged.js handler for Hederis single-source book output.
 * Embed this script in the preview HTML *after* the pagedjs CDN script
 * and *before* the call to Paged.preview().
 *
 * Fixes applied:
 *
 *   1. Empty visual-break blocks
 *      hblklinespace / hblkornspace / hblkseparator elements that have no
 *      text content collapse to zero height and pagedjs cannot measure them.
 *      Before layout: inject a non-breaking-space placeholder so the element
 *      has measurable height. After rendering: remove the placeholder and
 *      leave the element with a bare &nbsp; so the rendered pages preserve
 *      the space.
 *
 *   2. Empty split table rows
 *      When pagedjs breaks a table across a page boundary it can leave a
 *      "ghost" row on the continuation page that is completely empty (no
 *      text, no cells with content). This removes those rows after each
 *      page is laid out so the continuation page starts cleanly.
 */

(function () {
    'use strict';

    const BREAK_BLOCK_TYPES = ['hblklinespace', 'hblkornspace', 'hblkseparator'];
    const PLACEHOLDER_CLASS = 'hederis-space-placeholder';

    class HederisHandler extends Paged.Handler {
        constructor(chunker, polisher, caller) {
            super(chunker, polisher, caller);
        }

        // ── Phase 1: before pagedjs sees the content ─────────────────────────

        beforeParsed(content) {
            this._addSpacePlaceholders(content);
        }

        // ── Phase 2: after each page is laid out ─────────────────────────────

        afterPageLayout(pageFragment, page, breakToken) {
            this._removeEmptySplitRows(pageFragment);
        }

        // ── Phase 3: after all pages are rendered ────────────────────────────

        afterRendered(pages) {
            this._resolveSpacePlaceholders();
        }

        // ── Helpers ───────────────────────────────────────────────────────────

        _addSpacePlaceholders(root) {
            BREAK_BLOCK_TYPES.forEach(type => {
                root.querySelectorAll(`[data-hederis-type="${type}"]`).forEach(el => {
                    // Only act on elements that are genuinely empty — no text, no
                    // images, no other embedded content.
                    const isEmpty = !el.textContent.trim() &&
                                    !el.querySelector('img, svg, canvas, video');
                    if (isEmpty) {
                        const span = document.createElement('span');
                        span.className = PLACEHOLDER_CLASS;
                        span.setAttribute('aria-hidden', 'true');
                        span.textContent = ' '; // non-breaking space
                        el.appendChild(span);
                    }
                });
            });
        }

        _resolveSpacePlaceholders() {
            document.querySelectorAll('.' + PLACEHOLDER_CLASS).forEach(span => {
                const parent = span.parentNode;
                if (!parent) return;
                // Replace the placeholder span with a bare &nbsp; on the parent so
                // the rendered page retains the element's height.
                const onlyPlaceholder = !parent.textContent.replace(/ /g, '').trim();
                if (onlyPlaceholder) {
                    parent.textContent = ' ';
                } else {
                    span.remove();
                }
            });
        }

        _removeEmptySplitRows(fragment) {
            // Rows stamped with data-split-original by pagedjs when a table is
            // broken across a page can arrive empty on the continuation page.
            fragment.querySelectorAll('tr[data-split-original]').forEach(row => {
                if (!row.textContent.trim()) {
                    row.remove();
                }
            });
        }
    }

    Paged.registerHandlers(HederisHandler);
}());
