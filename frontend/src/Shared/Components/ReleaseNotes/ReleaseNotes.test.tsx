import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { renderWithProviders } from '../../../test/utils';
import ReleaseNotes from '.';
import { parseChangelog, releases, version } from './changelog';

describe('parseChangelog', () => {
  it('reads versions, headings, paragraphs and lists', () => {
    expect(parseChangelog('# Title\n\nIntro.\n\n## 2.1.0 (unreleased)\n\nHello.\n\n### New\n\n- One\n- Two\n\n## 2.0.0 (2026-12-28)\n\n- Old\n')).toEqual([
      { version: '2.1.0', date: 'unreleased', blocks: [
        { type: 'paragraph', text: 'Hello.' },
        { type: 'heading', text: 'New' },
        { type: 'list', items: ['One', 'Two'] },
      ] },
      { version: '2.0.0', date: '2026-12-28', blocks: [{ type: 'list', items: ['Old'] }] },
    ]);
  });

  it('has a version and notes for every release in CHANGELOG.md', () => {
    for (const release of releases) {
      expect(release.version).toMatch(/^\d+\.\d+\.\d+$/);
      expect(release.blocks.length).toBeGreaterThan(0);
    }
    expect(new Set(releases.map(r => r.version)).size).toBe(releases.length);
  });
});

describe('ReleaseNotes', () => {
  it('opens from the version number and closes again', async () => {
    const user = userEvent.setup();
    renderWithProviders(<ReleaseNotes />);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: `Version ${version}, show release notes` }));
    const dialog = await screen.findByRole('dialog', { name: 'Release notes' });
    expect(within(dialog).getByRole('heading', { name: '2.0.0' })).toBeInTheDocument();
    expect(within(dialog).getByText('92 games')).toBeInTheDocument();
    expect(within(dialog).getByText('./move-database.sh').tagName).toBe('CODE');
    expect(within(dialog).getByRole('link', { name: 'README' })).toHaveAttribute('href', expect.stringMatching(/^https:/));

    await user.click(within(dialog).getByRole('button', { name: 'Close release notes' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });
});
