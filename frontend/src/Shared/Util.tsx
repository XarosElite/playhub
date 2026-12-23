import { Image } from "@mantine/core";
import { IconDeviceGamepad2 } from "@tabler/icons-react";

import { PortProtocol } from "../Api/GameServer";

import minecraftLogo from '/minecraft_icon.svg';
import palworldLogo from '/palworld_icon.png';

/**
 * Map of Game Icons to display
 */
export const gameIconFact = (size: string): Map<string, JSX.Element> => new Map([
    ["minecraft", <Image w={size} h={size} src={minecraftLogo} />],
    ["palworld", <Image w={size} h={size} src={palworldLogo} />]
]);

/** A game's icon, or a general one for games without their own. */
export const gameIcon = (gameType: string, size: string): JSX.Element =>
    gameIconFact(size).get(gameType) ?? <IconDeviceGamepad2 size={size} stroke={1.5} />;

export const protocolLabel = (protocol: PortProtocol): string =>
    protocol === 'both' ? 'TCP + UDP' : protocol.toUpperCase();
