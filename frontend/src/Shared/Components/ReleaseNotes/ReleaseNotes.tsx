import React from 'react';
import { Anchor, Button, Code, Divider, Group, List, Modal, ScrollArea, Stack, Text, Title } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';

import { Block, releases, version } from './changelog';

/** Text with **bold**, `code` and [links](https://...). */
const inline = (text: string) =>
  text.split(/(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\(https:\/\/[^)]+\))/).map((part, i) => {
    const link = /^\[(.+)\]\((.+)\)$/.exec(part);
    if (link) return <Anchor key={i} href={link[2]} target="_blank" rel="noreferrer" inherit>{link[1]}</Anchor>;
    if (part.startsWith('**')) return <Text key={i} span inherit fw={700}>{part.slice(2, -2)}</Text>;
    if (part.startsWith('`')) return <Code key={i}>{part.slice(1, -1)}</Code>;
    return part;
  });

const renderBlock = (block: Block, key: number) => {
  switch (block.type) {
    case 'heading': return <Title key={key} order={4} size="h5" mt="xs">{block.text}</Title>;
    case 'paragraph': return <Text key={key} size="sm">{inline(block.text)}</Text>;
    case 'list': return (
      <List key={key} size="sm" spacing={6} pr="md">
        {block.items.map((item, i) => <List.Item key={i}>{inline(item)}</List.Item>)}
      </List>
    );
  }
};

/** The version number. Clicking it shows what changed in each release. */
const ReleaseNotes: React.FC = () => {
  const [opened, { open, close }] = useDisclosure();
  return (
    <>
      <Button variant="light" size="compact-xs" radius="xl" onClick={open} aria-label={`Version ${version}, show release notes`}>
        v{version}
      </Button>
      <Modal
        opened={opened}
        onClose={close}
        title={<Text fw={700} size="lg">Release notes</Text>}
        size="lg"
        overlayProps={{ blur: 3 }}
        scrollAreaComponent={ScrollArea.Autosize}
        closeButtonProps={{ 'aria-label': 'Close release notes' }}
      >
        <Stack gap="lg">
          {releases.map((release, i) => (
            <React.Fragment key={release.version}>
              {i > 0 && <Divider />}
              <Stack gap="xs" component="section" aria-label={`Version ${release.version}`}>
                <Group gap="xs" align="baseline">
                  <Title order={3} size="h4">{release.version}</Title>
                  <Text size="sm" c="dimmed">{release.date}</Text>
                </Group>
                {release.blocks.map(renderBlock)}
              </Stack>
            </React.Fragment>
          ))}
        </Stack>
      </Modal>
    </>
  );
};

export default ReleaseNotes;
