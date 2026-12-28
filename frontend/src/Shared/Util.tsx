import { Image } from "@mantine/core";
import { IconDeviceGamepad2 } from "@tabler/icons-react";

import { PortProtocol } from "../Api/GameServer";

/** Every file in assets/games is the icon of the game it is named after, e.g. rust.png. */
const icons = new Map(
    Object.entries(import.meta.glob<string>('../assets/games/*.{png,svg}', { eager: true, query: '?url', import: 'default' }))
        .map(([path, url]) => [path.replace(/^.*\/|\.\w+$/g, ''), url])
);
// The two editions share their icon.
icons.set('minecraft_bedrock', icons.get('minecraft')!);

/** A game's icon, or a general one for games without their own. */
export const gameIcon = (gameType: string, size: string): JSX.Element =>
    icons.has(gameType)
        ? <Image w={size} h={size} fit="contain" src={icons.get(gameType)} alt="" loading="lazy" />
        : <IconDeviceGamepad2 size={size} stroke={1.5} />;

export const protocolLabel = (protocol: PortProtocol): string =>
    protocol === 'both' ? 'TCP + UDP' : protocol.toUpperCase();
