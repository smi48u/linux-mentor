import unittest

from linux_mentor import system


class SystemTest(unittest.TestCase):
    def test_arch_family_includes_cachyos_via_id_like(self):
        info = system.detect_system('ID=cachyos\nID_LIKE="arch"\nPRETTY_NAME="CachyOS"\n', shell="/bin/zsh")
        self.assertEqual(info, {"dystrybucja": "cachyos", "rodzina": "arch",
                               "nazwa": "CachyOS", "powloka": "zsh"})

    def test_debian_and_ubuntu(self):
        info = system.detect_system('ID=debian\nID_LIKE=debian\nPRETTY_NAME="Debian GNU/Linux 13"\n',
                                    shell="/bin/bash")
        self.assertEqual((info["rodzina"], info["nazwa"], info["powloka"]), ("debian", "Debian GNU/Linux 13", "bash"))
        info = system.detect_system('ID=ubuntu\nID_LIKE=debian\nPRETTY_NAME="Ubuntu 24.04"\n', shell="")
        self.assertEqual(info["rodzina"], "ubuntu")
        self.assertEqual(info["powloka"], "sh")

    def test_missing_file_is_inna(self):
        info = system.detect_system("", shell="/usr/bin/fish")
        self.assertEqual(info["rodzina"], "inna")
        self.assertEqual(info["powloka"], "fish")
        info = system.detect_system("", shell="")
        self.assertEqual(info["powloka"], "sh")

    def test_reads_etc_os_release_by_default(self):
        info = system.detect_system()
        self.assertIn(info["rodzina"], ("arch", "debian", "ubuntu", "inna"))
        self.assertTrue(info["nazwa"])
