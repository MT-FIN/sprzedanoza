import sys, urllib.parse
def filt(teryt, d_from=None, d_to=None):
    c = [f'<fes:PropertyIsEqualTo><fes:ValueReference>TERYT</fes:ValueReference><fes:Literal>{teryt}</fes:Literal></fes:PropertyIsEqualTo>']
    if d_from: c.append(f'<fes:PropertyIsGreaterThanOrEqualTo><fes:ValueReference>DOK_DATA</fes:ValueReference><fes:Literal>{d_from}</fes:Literal></fes:PropertyIsGreaterThanOrEqualTo>')
    if d_to: c.append(f'<fes:PropertyIsLessThan><fes:ValueReference>DOK_DATA</fes:ValueReference><fes:Literal>{d_to}</fes:Literal></fes:PropertyIsLessThan>')
    body = ''.join(c) if len(c) == 1 else '<fes:And>' + ''.join(c) + '</fes:And>'
    return '<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0">' + body + '</fes:Filter>'
if __name__ == '__main__':
    print(urllib.parse.quote(filt(*sys.argv[1:])))
