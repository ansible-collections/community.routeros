# Copyright (c) Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

# Make coding more python3-ish
from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from ansible_collections.community.internal_test_tools.tests.unit.compat.mock import patch
from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import set_module_args

from ansible_collections.community.routeros.plugins.modules import facts
from .routeros_module import TestRouterosModule, load_fixture


class TestRouterosFactsModule(TestRouterosModule):

    module = facts

    def setUp(self):
        super(TestRouterosFactsModule, self).setUp()
        self.mock_run_commands = patch('ansible_collections.community.routeros.plugins.modules.facts.run_commands')
        self.run_commands = self.mock_run_commands.start()

    def tearDown(self):
        super(TestRouterosFactsModule, self).tearDown()
        self.mock_run_commands.stop()

    def load_fixtures(self, commands=None):
        def load_from_file(*args, **kwargs):
            module = args
            commands = kwargs['commands']
            output = list()

            for command in commands:
                filename = str(command).split(' | ', 1)[0].replace(' ', '_')
                output.append(load_fixture('facts%s' % filename))
            return output

        self.run_commands.side_effect = load_from_file

    def test_facts_default(self):
        with set_module_args(dict(gather_subset='default')):
            result = self.execute_module()
        self.assertEqual(
            result['ansible_facts']['ansible_net_hostname'], 'MikroTik'
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_version'], '6.42.5 (stable)'
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_model'], 'RouterBOARD 3011UiAS'
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_serialnum'], '1234567890'
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_arch'], 'x86'
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_uptime'], '3h28m52s'
        )

    def test_facts_hardware(self):
        with set_module_args(dict(gather_subset='hardware')):
            result = self.execute_module()
        self.assertEqual(
            result['ansible_facts']['ansible_net_spacefree_mb'], 64921.6
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_spacetotal_mb'], 65024.0
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_memfree_mb'], 988.3
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_memtotal_mb'], 1010.8
        )

    def test_facts_config(self):
        with set_module_args(dict(gather_subset='config')):
            result = self.execute_module()
        self.assertIsInstance(
            result['ansible_facts']['ansible_net_config'], str
        )

        self.assertIsInstance(
            result['ansible_facts']['ansible_net_config_nonverbose'], str
        )

    def test_facts_interfaces(self):
        with set_module_args(dict(gather_subset='interfaces')):
            result = self.execute_module()
        self.assertIn(
            result['ansible_facts']['ansible_net_all_ipv4_addresses'][0], ['10.37.129.3', '10.37.0.0', '192.168.88.1']
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_all_ipv6_addresses'], ['fe80::21c:42ff:fe36:5290']
        )
        self.assertEqual(
            result['ansible_facts']['ansible_net_all_ipv6_addresses'][0],
            result['ansible_facts']['ansible_net_interfaces']['ether1']['ipv6'][0]['address']
        )
        self.assertEqual(
            len(result['ansible_facts']['ansible_net_interfaces'].keys()), 11
        )
        self.assertEqual(
            len(result['ansible_facts']['ansible_net_neighbors']), 4
        )

    @staticmethod
    def _interface_print_detail(count, index_width):
        # Build '/interface print detail without-paging' output for count interfaces,
        # with the index right-aligned to index_width.
        # Modeled on the report in issue #484 (110 interfaces): RouterOS 7.21.5 printed
        # the indices 0-9 with one leading space, while 7.24.5 and 7.25.2 printed them
        # with two leading spaces.
        lines = ['Flags: D - dynamic, X - disabled, R - running, S - slave']
        for index in range(count):
            lines.append('%*d  R  name="ether%d" default-name="ether%d" type="ether" mtu=1500 actual-mtu=1500' % (
                index_width, index, index + 1, index + 1))
            lines.append('       mac-address=00:1C:42:36:%02X:%02X last-link-up-time=sep/25/2018 06:30:04' % (
                index // 256, index % 256))
            lines.append('       link-downs=0')
        return '\n'.join(lines) + '\n'

    def _check_interfaces_index_padding(self, index_width):
        address_print = '\n'.join([
            'Flags: X - disabled, I - invalid, D - dynamic',
            ' 0   address=192.168.88.1/24 network=192.168.88.0 interface=ether1',
            '     actual-interface=ether1',
        ]) + '\n'
        self.run_commands.return_value = [
            self._interface_print_detail(110, index_width),
            address_print,
            '',
            '',
        ]
        interfaces = self.module.Interfaces(module=None)
        interfaces.populate()
        facts = interfaces.facts

        self.assertEqual(len(facts['interfaces']), 110)
        for index in range(110):
            self.assertIn('ether%d' % (index + 1), facts['interfaces'])
        self.assertEqual(facts['interfaces']['ether1']['mac-address'], '00:1C:42:36:00:00')
        self.assertEqual(facts['interfaces']['ether10']['mac-address'], '00:1C:42:36:00:09')
        self.assertEqual(facts['interfaces']['ether110']['mac-address'], '00:1C:42:36:00:6D')
        self.assertEqual(facts['interfaces']['ether1']['ipv4'], [dict(address='192.168.88.1', subnet='24')])
        self.assertEqual(facts['all_ipv4_addresses'], ['192.168.88.1'])

    def test_facts_interfaces_index_padding_7_21(self):
        self._check_interfaces_index_padding(index_width=2)

    def test_facts_interfaces_index_padding_7_24(self):
        self._check_interfaces_index_padding(index_width=3)

    def test_facts_routing_index_padding_7_24(self):
        lines = ['Flags: X - disabled, A - active, D - dynamic, C - connect, S - static']
        for index in range(110):
            lines.append('%3d A S  dst-address=10.0.%d.0/24 gateway=10.10.66.2 distance=1 scope=30 target-scope=10' % (
                index, index))
            lines.append('        routing-mark=main')
        routing = self.module.Routing(module=None)
        preprocessed = routing.preprocess('\n'.join(lines) + '\n')

        self.assertEqual(len(preprocessed), 110)
        for index, line in enumerate(preprocessed):
            self.assertIn('dst-address=10.0.%d.0/24 ' % index, line)
            self.assertTrue(line.endswith('routing-mark=main'), line)

    def _interfaces_with_spaces(self):
        # RouterOS prints a value that contains spaces in double quotes, for example name="uplink a".
        self.run_commands.return_value = [
            load_fixture('facts/interface_print_detail_without-paging_spaces'),
            load_fixture('facts/ip_address_print_detail_without-paging_spaces'),
            '',
            load_fixture('facts/ip_neighbor_print_detail_without-paging_spaces'),
        ]
        interfaces = self.module.Interfaces(module=None)
        interfaces.populate()
        return interfaces.facts

    def test_facts_interfaces_spaces_in_name(self):
        facts = self._interfaces_with_spaces()

        self.assertEqual(
            sorted(facts['interfaces']),
            ['ether1', 'ether1 spare', 'lab  vlan 10', 'uplink a', 'uplink b', 'uplink x'],
        )
        self.assertEqual(facts['interfaces']['uplink x']['name'], 'uplink x')
        self.assertEqual(facts['interfaces']['uplink x']['default-name'], 'ether5')
        self.assertEqual(facts['interfaces']['uplink a']['mac-address'], '00:1C:42:36:52:92')
        self.assertEqual(facts['interfaces']['uplink b']['mac-address'], '00:1C:42:36:52:93')
        self.assertEqual(facts['interfaces']['ether1']['mac-address'], '00:1C:42:36:52:90')
        self.assertEqual(facts['interfaces']['ether1 spare']['mac-address'], '00:1C:42:36:52:91')

    def test_facts_interfaces_spaces_in_name_addresses(self):
        facts = self._interfaces_with_spaces()

        self.assertEqual(facts['interfaces']['ether1']['ipv4'], [dict(address='192.168.88.1', subnet='24')])
        self.assertEqual(facts['interfaces']['ether1 spare']['ipv4'], [dict(address='192.168.89.1', subnet='24')])
        self.assertEqual(facts['interfaces']['uplink a']['ipv4'], [dict(address='10.20.1.1', subnet='24')])
        self.assertEqual(facts['interfaces']['uplink b']['ipv4'], [dict(address='10.20.2.1', subnet='24')])
        self.assertEqual(facts['interfaces']['uplink x']['ipv4'], [dict(address='10.20.0.1', subnet='24')])
        self.assertEqual(facts['interfaces']['lab  vlan 10']['ipv4'], [dict(address='10.20.5.1', subnet='24')])
        self.assertEqual(
            facts['all_ipv4_addresses'],
            ['192.168.88.1', '192.168.89.1', '10.20.1.1', '10.20.2.1', '10.20.0.1', '10.20.5.1'],
        )

    def test_facts_interfaces_spaces_in_name_neighbors(self):
        facts = self._interfaces_with_spaces()

        self.assertEqual([neighbor['interface'] for neighbor in facts['neighbors']], ['uplink x', 'uplink a'])
        self.assertEqual(facts['neighbors'][0]['identity'], 'router1')
        self.assertEqual(facts['neighbors'][0]['version'], '7.16 (stable)')

    def test_facts_interfaces_no_ipv6(self):
        fixture = load_fixture(
            'facts/ipv6_address_print_detail_without-paging_no-ipv6'
        )
        interfaces = self.module.Interfaces(module=self.module)
        addresses = interfaces.parse_detail(data=fixture)
        result = interfaces.populate_addresses(data=addresses, family='ipv6')

        self.assertEqual(result, None)

    def _routing_with_spaces(self):
        # RouterOS prints a value that contains spaces in double quotes, for example name="core a".
        self.run_commands.return_value = [
            load_fixture('facts/routing_bgp_peer_print_detail_without-paging_spaces'),
            load_fixture('facts/routing_bgp_vpnv4-route_print_detail_without-paging_spaces'),
            load_fixture('facts/routing_bgp_instance_print_detail_without-paging_spaces'),
            '',
            load_fixture('facts/routing_ospf_instance_print_detail_without-paging_spaces'),
            load_fixture('facts/routing_ospf_neighbor_print_detail_without-paging_spaces'),
        ]
        routing = self.module.Routing(module=None)
        routing.populate()
        return routing.facts

    def test_facts_routing_spaces_in_bgp_peer_name(self):
        facts = self._routing_with_spaces()

        self.assertEqual(set(facts['bgp_peer']), set(['core a', 'core b', 'edge']))
        self.assertEqual(facts['bgp_peer']['core a']['name'], 'core a')
        self.assertEqual(facts['bgp_peer']['core a']['remote-address'], '192.0.2.1')
        self.assertEqual(facts['bgp_peer']['core a']['remote-as'], '64496')
        self.assertEqual(facts['bgp_peer']['core a']['instance'], 'core as')
        self.assertEqual(facts['bgp_peer']['core b']['name'], 'core b')
        self.assertEqual(facts['bgp_peer']['core b']['remote-address'], '192.0.2.2')
        self.assertEqual(facts['bgp_peer']['core b']['remote-as'], '64497')
        self.assertEqual(facts['bgp_peer']['edge']['remote-address'], '192.0.2.3')

    def test_facts_routing_spaces_in_bgp_instance_name(self):
        facts = self._routing_with_spaces()

        self.assertEqual(set(facts['bgp_instance']), set(['core as', 'core bs', 'default']))
        self.assertEqual(facts['bgp_instance']['core as']['name'], 'core as')
        self.assertEqual(facts['bgp_instance']['core as']['as'], '64496')
        self.assertEqual(facts['bgp_instance']['core bs']['as'], '64497')
        self.assertEqual(facts['bgp_instance']['core bs']['client-to-client-reflection'], 'no')

    def test_facts_routing_spaces_in_ospf_instance_name(self):
        facts = self._routing_with_spaces()

        self.assertEqual(set(facts['ospf_instance']), set(['default', 'ospf lab', 'ospf main']))
        self.assertEqual(facts['ospf_instance']['ospf main']['name'], 'ospf main')
        self.assertEqual(facts['ospf_instance']['ospf main']['router-id'], '192.0.2.1')
        self.assertEqual(facts['ospf_instance']['ospf lab']['router-id'], '192.0.2.2')
        self.assertEqual(facts['ospf_instance']['ospf lab']['redistribute-connected'], 'as-type-1')

    def test_facts_routing_spaces_in_vpnv4_route_interface(self):
        facts = self._routing_with_spaces()

        self.assertEqual(set(facts['bgp_vpnv4_route']), set(['bridge1', 'gre core a', 'gre core b']))
        self.assertEqual(facts['bgp_vpnv4_route']['gre core a']['interface'], 'gre core a')
        self.assertEqual(facts['bgp_vpnv4_route']['gre core a']['dst-address'], '198.51.100.0/30')
        self.assertEqual(facts['bgp_vpnv4_route']['gre core b']['dst-address'], '198.51.100.4/30')

    def test_facts_routing_spaces_in_ospf_neighbor_instance(self):
        facts = self._routing_with_spaces()

        self.assertEqual(set(facts['ospf_neighbor']), set(['ospf lab', 'ospf main']))
        self.assertEqual(facts['ospf_neighbor']['ospf main']['instance'], 'ospf main')
        self.assertEqual(facts['ospf_neighbor']['ospf main']['interface'], 'gre core a')
        self.assertEqual(facts['ospf_neighbor']['ospf main']['address'], '192.0.2.9')
        self.assertEqual(facts['ospf_neighbor']['ospf lab']['interface'], 'gre core b')
        self.assertEqual(facts['ospf_neighbor']['ospf lab']['address'], '192.0.2.12')

    def test_facts_routing_key_matches_name(self):
        # The key of a record is the value of its own name, instance or interface field.
        routing = self.module.Routing(module=None)
        self.assertEqual(routing.parse_name('0 name=unquoted instance=main'), 'unquoted')
        self.assertEqual(routing.parse_name('0 name="peer-" instance=main'), 'peer-')
        self.assertEqual(routing.parse_name('0 name="" instance=main'), None)
        self.assertEqual(routing.parse_name('0 instance=main'), None)
        self.assertEqual(routing.parse_instance_name('0 instance="ospf main" interface=ether1'), 'ospf main')
        self.assertEqual(routing.parse_interface('0 gateway=192.0.2.1 interface="gre core a"'), 'gre core a')

    def _populate_interfaces(self, suffix, ipv4=False, ipv6=False):
        # Run the Interfaces subset on made-up output in which the address
        # lists name an interface that '/interface print' does not list.
        self.run_commands.return_value = [
            load_fixture('facts/interface_print_detail_without-paging_missing-interface'),
            load_fixture('facts/ip_address_print_detail_without-paging_%s' % suffix) if ipv4 else '',
            load_fixture('facts/ipv6_address_print_detail_without-paging_%s' % suffix) if ipv6 else '',
            '',
        ]
        interfaces = self.module.Interfaces(module=None)
        interfaces.populate()
        return interfaces.facts

    def test_facts_interfaces_ipv4_missing_interface(self):
        facts = self._populate_interfaces('missing-interface', ipv4=True)

        self.assertEqual(sorted(facts['interfaces']), ['ether1', 'gone1'])
        self.assertEqual(facts['interfaces']['ether1']['type'], 'ether')
        self.assertEqual(facts['interfaces']['ether1']['ipv4'], [dict(address='192.0.2.1', subnet='24')])
        self.assertEqual(facts['interfaces']['gone1'], {
            'type': 'ansible:mismatch',
            'ipv4': [dict(address='198.51.100.1', subnet='24')],
        })
        self.assertEqual(facts['all_ipv4_addresses'], ['192.0.2.1', '198.51.100.1'])
        self.assertEqual(facts['all_ipv6_addresses'], [])

    def test_facts_interfaces_ipv6_missing_interface(self):
        facts = self._populate_interfaces('missing-interface', ipv6=True)

        self.assertEqual(sorted(facts['interfaces']), ['ether1', 'gone1'])
        self.assertEqual(facts['interfaces']['ether1']['type'], 'ether')
        self.assertEqual(facts['interfaces']['ether1']['ipv6'], [dict(address='2001:db8::1', subnet='64')])
        self.assertEqual(facts['interfaces']['gone1'], {
            'type': 'ansible:mismatch',
            'ipv6': [dict(address='2001:db8:1::1', subnet='64')],
        })
        self.assertEqual(facts['all_ipv6_addresses'], ['2001:db8::1', '2001:db8:1::1'])
        self.assertEqual(facts['all_ipv4_addresses'], [])

    def test_facts_unquoted_list_and_zone(self):
        line = ' 0 interface=ether1,bridge1 address=fe80::1%ether1 identity="core a"'
        expected = {'interface': 'ether1,bridge1', 'address': 'fe80::1%ether1', 'identity': 'core a'}
        for subset in (self.module.Interfaces, self.module.Routing):
            self.assertEqual(dict(subset.DETAIL_RE.findall(line)), expected)
            # '*<id>' is a removed interface and is not matched
            self.assertEqual(subset.DETAIL_RE.findall('gateway=ether1,*2E'), [('gateway', 'ether1')])

    def test_facts_interfaces_ipv4_removed_interface_is_skipped(self):
        # An address on a removed interface is printed with a '*<id>' interface
        # value, which DETAIL_RE does not match, so the address is skipped.
        # This passes with and without the fix for missing interfaces.
        facts = self._populate_interfaces('removed-interface', ipv4=True)

        self.assertEqual(sorted(facts['interfaces']), ['ether1'])
        self.assertEqual(facts['interfaces']['ether1']['ipv4'], [dict(address='192.0.2.1', subnet='24')])
        self.assertEqual(facts['all_ipv4_addresses'], ['192.0.2.1'])

    def test_facts_routing(self):
        with set_module_args(dict(gather_subset='routing')):
            result = self.execute_module()
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['name'], ['iBGP_BRAS.TYRMA']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['instance'], ['MAIN_AS_STARKDV']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['remote-address'], ['10.10.100.1']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['remote-as'], ['64520']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['nexthop-choice'], ['default']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['multihop'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['route-reflect'], ['yes']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['hold-time'], ['3m']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['ttl'], ['default']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['address-families'], ['ip,l2vpn,vpnv4']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['update-source'], ['LAN_KHV']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['default-originate'], ['never']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['remove-private-as'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['as-override'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['passive'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_peer']['iBGP_BRAS.TYRMA']['use-bfd'], ['yes']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_vpnv4_route']['GRE_TYRMA']['route-distinguisher'], ['64520:666']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_vpnv4_route']['GRE_TYRMA']['dst-address'], ['10.10.66.8/30']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_vpnv4_route']['GRE_TYRMA']['gateway'], ['10.10.100.1']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_vpnv4_route']['GRE_TYRMA']['interface'], ['GRE_TYRMA']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_vpnv4_route']['GRE_TYRMA']['in-label'], ['6136']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_vpnv4_route']['GRE_TYRMA']['out-label'], ['6136']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_vpnv4_route']['GRE_TYRMA']['bgp-local-pref'], ['100']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_vpnv4_route']['GRE_TYRMA']['bgp-origin'], ['incomplete']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_vpnv4_route']['GRE_TYRMA']['bgp-ext-communities'], ['RT:64520:666']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['name'], ['default']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['as'], ['65530']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['router-id'], ['0.0.0.0']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['redistribute-connected'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['redistribute-static'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['redistribute-rip'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['redistribute-ospf'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['redistribute-other-bgp'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['client-to-client-reflection'], ['yes']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_bgp_instance']['default']['ignore-as-path-len'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_route']['altegro']['dst-address'], ['10.10.66.0/30']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_route']['altegro']['pref-src'], ['10.10.66.1']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_route']['altegro']['gateway'], ['bridge1']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_route']['altegro']['gateway-status'], ['bridge1']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_route']['altegro']['distance'], ['0']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_route']['altegro']['scope'], ['10']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_route']['altegro']['routing-mark'], ['altegro']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['name'], ['default']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['router-id'], ['10.10.50.1']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['distribute-default'], ['never']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['redistribute-connected'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['redistribute-static'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['redistribute-rip'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['redistribute-bgp'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['redistribute-other-ospf'], ['no']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['metric-default'], ['1']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['metric-connected'], ['20']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['metric-static'], ['20']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['metric-rip'], ['20']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['metric-bgp'], ['auto']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['metric-other-ospf'], ['auto']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['in-filter'], ['ospf-in']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_instance']['default']['out-filter'], ['ospf-out']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['instance'], ['default']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['router-id'], ['10.10.100.1']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['address'], ['10.10.1.2']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['interface'], ['GRE_TYRMA']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['priority'], ['1']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['dr-address'], ['0.0.0.0']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['backup-dr-address'], ['0.0.0.0']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['state'], ['Full']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['state-changes'], ['15']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['ls-retransmits'], ['0']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['ls-requests'], ['0']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['db-summaries'], ['0']
        )
        self.assertIn(
            result['ansible_facts']['ansible_net_ospf_neighbor']['default']['adjacency'], ['6h8m46s']
        )
