"""Configuration from the environment: defaults apart from Agent Manager GD, one line naming each wrong value."""

import os
import unittest

from manager import config
from manager.config import ConfigError, load

HOME = "/home/you"


def env(**values):
    return {"HOME": HOME, **values}


class DefaultsTest(unittest.TestCase):
    def test_no_default_is_a_value_of_the_live_agent_manager_gd(self):
        c = load(env())
        self.assertNotEqual(c.port, 8790)
        self.assertNotIn(c.port, range(8765, 8790))  # Archivist's engines
        self.assertNotEqual(c.socket, "agmgd")
        self.assertNotIn("agent-manager-gd", c.home)
        self.assertEqual(c.host, "127.0.0.1")
        self.assertEqual((config.DEFAULT_PORT, config.DEFAULT_SOCKET, config.DEFAULT_FOLDER), (8730, "manaiger", "manaiger"))
        self.assertEqual(c.home, os.path.join(HOME, ".local", "share", "manaiger"))

    def test_xdg_data_home_is_followed(self):
        self.assertEqual(load(env(XDG_DATA_HOME="/data/you")).home, "/data/you/manaiger")

    def test_every_variable_is_documented_in_env_example(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "..", "..", ".env.example"), encoding="utf-8") as f:
            text = f.read()
        for name in config.VARIABLES:
            self.assertIn(name + "=", text, name)


class VariablesTest(unittest.TestCase):
    def test_manager_variables_are_read(self):
        c = load(env(MANAGER_PORT="8731", MANAGER_HOME="/tmp/m", MANAGER_TMUX_SOCKET="trial-1"))
        self.assertEqual((c.port, c.home, c.socket), (8731, "/tmp/m", "trial-1"))

    def test_agmgd_variables_are_still_read_when_manager_ones_are_not_set(self):
        c = load(env(AGMGD_PORT="8732", AGMGD_HOME="/tmp/old", AGMGD_TMUX_SOCKET="old-socket"))
        self.assertEqual((c.port, c.home, c.socket), (8732, "/tmp/old", "old-socket"))
        c = load(env(AGMGD_PORT="8732", MANAGER_PORT="8733"))
        self.assertEqual(c.port, 8733)  # the new prefix wins

    def test_inside_an_agent_manager_gd_session_its_variables_are_ignored(self):
        # there, AGMGD_HOME and AGMGD_PORT describe the live engine: following them would land on it
        live = env(AGMGD_SESSION="ab12cd34", AGMGD_HOME="/home/you/.local/share/agent-manager-gd", AGMGD_PORT="8790")
        c = load(live)
        self.assertEqual((c.port, c.socket), (8730, "manaiger"))
        self.assertTrue(c.home.endswith("/manaiger"))
        self.assertEqual(config.setting("PORT", live), ("", ""))

    def test_localhost_is_accepted_and_binds_127_0_0_1(self):
        self.assertEqual(load(env(MANAGER_HOST="localhost")).host, "127.0.0.1")


class RefusalsTest(unittest.TestCase):
    def refused(self, variable, **values):
        with self.assertRaises(ConfigError) as e:
            load(env(**values))
        message = str(e.exception)
        self.assertTrue(message.startswith(variable + ":"), message)
        self.assertNotIn("\n", message)  # one line
        return message

    def test_a_wrong_value_is_refused_with_its_variable(self):
        self.refused("MANAGER_PORT", MANAGER_PORT="eighty")
        self.refused("MANAGER_PORT", MANAGER_PORT="70000")
        self.refused("MANAGER_PORT", MANAGER_PORT="0")
        self.refused("MANAGER_HOME", MANAGER_HOME="relative/folder")
        self.refused("MANAGER_TMUX_SOCKET", MANAGER_TMUX_SOCKET="a/b")
        self.refused("MANAGER_HOST_SAMPLE", MANAGER_HOST_SAMPLE="often")
        self.refused("AGMGD_PORT", AGMGD_PORT="x")  # the old name is named when it is the one read

    def test_a_network_address_is_refused(self):
        self.assertIn("127.0.0.1 only", self.refused("MANAGER_HOST", MANAGER_HOST="0.0.0.0"))
        self.refused("MANAGER_HOST", MANAGER_HOST="192.168.1.10")

    def test_the_live_engines_port_socket_and_folder_are_refused(self):
        self.assertIn("Agent Manager GD", self.refused("MANAGER_PORT", MANAGER_PORT="8790"))
        self.refused("MANAGER_TMUX_SOCKET", MANAGER_TMUX_SOCKET="agmgd")
        self.refused("MANAGER_HOME", MANAGER_HOME="/home/you/.local/share/agent-manager-gd")
        self.refused("AGMGD_TMUX_SOCKET", AGMGD_TMUX_SOCKET="agmgd")
        self.refused("MANAGER_HOME", XDG_DATA_HOME="/x", MANAGER_HOME="/x/agent-manager-gd/")


class ClientSettingsTest(unittest.TestCase):
    """Loop 004: how many sessions a client may run, and whether they may push and merge (the owner's to decide)."""

    def test_defaults_two_running_and_no_push(self):
        c = load(env())
        self.assertEqual((c.client_max_running, c.client_git), (2, False))

    def test_values_are_read(self):
        c = load(env(MANAGER_CLIENT_MAX_RUNNING="0", MANAGER_CLIENT_GIT="on"))
        self.assertEqual((c.client_max_running, c.client_git), (0, True))

    def test_a_wrong_value_names_its_variable(self):
        for name, value in (("MANAGER_CLIENT_MAX_RUNNING", "-1"), ("MANAGER_CLIENT_MAX_RUNNING", "two"),
                            ("MANAGER_CLIENT_GIT", "maybe")):
            with self.assertRaises(ConfigError) as e:
                load(env(**{name: value}))
            self.assertIn(name, str(e.exception))


if __name__ == "__main__":
    unittest.main()
