import { MantineProvider } from '@mantine/core';
import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { gameIcon } from './Util';

const iconOf = (gameType: string) =>
  render(<MantineProvider>{gameIcon(gameType, '1rem')}</MantineProvider>).container;

describe('gameIcon', () => {
  it.each(['minecraft', 'palworld', 'rust', 'seven_days_to_die'])('shows the icon named after %s', gameType => {
    expect(iconOf(gameType).querySelector('img')?.getAttribute('src')).toContain(gameType);
  });

  it('gives both Minecraft editions the same icon', () => {
    expect(iconOf('minecraft_bedrock').querySelector('img')?.getAttribute('src')).toContain('minecraft.svg');
  });

  it('shows a general icon for a game without its own', () => {
    const container = iconOf('unknown_game');
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('svg')).not.toBeNull();
  });
});
