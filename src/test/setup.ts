import '@testing-library/jest-dom';
import { vi } from 'vitest';

// jsdom has no layout engine; the authenticated shell scrolls to the top on every route change.
Object.defineProperty(window, 'scrollTo', {
  configurable: true,
  writable: true,
  value: vi.fn(),
});