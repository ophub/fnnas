#!/usr/bin/env python3
"""Exercise the actual renas sed blocks and an image-file MBR update."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'renas').read_text()


def update_config(path, variable):
    start = SOURCE.index(f'[[ -f "${{{variable}}}" ]] && {{')
    block = SOURCE[start:SOURCE.index('\n    }', start)]
    command = block[block.index('sed -i'):]
    end = command.index(f'"${{{variable}}}"') + len(f'"${{{variable}}}"')
    command = command[:end]
    subprocess.run(['bash', '-c', 'FDTFILE=working_s905x3-usbdelay10s.dtb\n'
                    'uenv_rootdev="UUID=test-root"\n'
                    f'{variable}="$1"\n' + command, 'test', str(path)], check=True)


class BootConfigurationTests(unittest.TestCase):
    def test_uenv_custom_filename_and_unrelated_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'uEnv.txt'
            path.write_text('FDT=/dtb/amlogic/meson-sm1-yzd-s18.dtb\n'
                            'APPEND=root=LABEL=ROOTFS\n'
                            '# keep rk-example.dtb\n')
            update_config(path, 'uenv_conf_file')
            self.assertEqual(path.read_text(),
                             'FDT=/dtb/amlogic/working_s905x3-usbdelay10s.dtb\n'
                             'APPEND=root=UUID=test-root\n# keep rk-example.dtb\n')

    def test_extlinux_case_whitespace_and_other_dtb(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'extlinux.conf'
            path.write_text('  FDT /dtb/amlogic/meson-sm1-yzd-s18.dtb\n'
                            '\tfdt /dtb/rockchip/rk-example.dtb\n'
                            '  APPEND root=LABEL=ROOTFS\n# keep meson-test.dtb\n')
            update_config(path, 'boot_extlinux_file')
            self.assertEqual(path.read_text(),
                             '  FDT /dtb/amlogic/working_s905x3-usbdelay10s.dtb\n'
                             '\tfdt /dtb/rockchip/working_s905x3-usbdelay10s.dtb\n'
                             '  APPEND root=UUID=test-root\n# keep meson-test.dtb\n')

    def test_mbr_id_changes_without_changing_partitions(self):
        if not shutil.which('sfdisk'):
            self.skipTest('sfdisk is required')
        command = re.search(r'^        sfdisk --disk-id .*$', SOURCE, re.M)
        self.assertIsNotNone(command)
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'test.img'
            with image.open('wb') as stream:
                stream.truncate(32 * 1024 * 1024)
            subprocess.run(['sfdisk', str(image)], input='label: dos\nstart=2048,size=8192,type=c\nstart=10240,size=8192,type=83\n',
                           text=True, check=True, capture_output=True)
            import json
            before = json.loads(subprocess.check_output(['sfdisk', '--json', str(image)]))['partitiontable']['partitions']
            subprocess.run(['bash', '-c', 'loop_new="$1"; FAT_ID_RAW=105d5761; '
                            + command.group().strip().removesuffix(' ||'), 'test', str(image)], check=True)
            after = json.loads(subprocess.check_output(['sfdisk', '--json', str(image)]))['partitiontable']
            self.assertEqual(after['id'], '0x105d5761')
            self.assertEqual(before, after['partitions'])


if __name__ == '__main__':
    unittest.main()
