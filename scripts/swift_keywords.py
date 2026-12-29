"""Every keyword of the Swift grammar, sorted by the rule that recognises it.

tests/test_font.py checks this table against tests/swift-keywords.txt,
which scripts/check_swift.py extracts from swift-syntax's KeywordSpec.swift.
"""

def _w(s):
    return s.split()

# Reserved words: coloured everywhere except after "." and as argument labels.
RESERVED = _w("""
    associatedtype break case catch class continue default defer deinit do else enum
    extension fallthrough fileprivate for func guard if import in inout internal is as let
    operator precedencegroup private protocol public repeat rethrows return static struct
    subscript switch throw throws try typealias var where while""")

# Reserved words that are values: "x ? nil : y", "[true: 1]" still coloured before ":".
VALUES = _w("Any Self false init nil self super true")

# Reserved words that can only be argument labels right after "(" or ",": "f(for x: T)".
LABEL_ONLY = _w("""
    associatedtype as catch class default defer do else enum extension for func guard import
    in is operator protocol return struct where while""")

# Still keywords after a dot: "x.self", "T.Type", "super.init".
AFTER_DOT = _w("self init Type Protocol")

# Contextual words distinctive enough to colour wherever they are not a label or a call.
UNIQUE = _w("""
    async await reasync mutating nonmutating nonisolated nonsending didSet willSet
    __consuming __owned __shared __setter_access _borrow _borrowing _consuming _const
    _linear _local _modify _move _mutating _read
    unsafeAddress unsafeMutableAddress addressWithNativeOwner addressWithOwner
    mutableAddressWithNativeOwner mutableAddressWithOwner""")

# Declaration modifiers: need a following word, and are never first in an argument list.
MODIFIER = _w("""
    actor convenience distributed dynamic final indirect lazy macro open optional override
    package required yielding""")

# Specifiers and operators that may start an argument or a capture list item.
SPECIFIER = _w("""
    borrowing consume consuming copy discard each isolated scoped sending unowned unsafe
    weak yield""")

# Fixity: only before another declaration keyword.
FIXITY = _w("prefix infix postfix")

# Before an upper-case name, "(", "~" or "@".
OPAQUE = _w("any some")

# Accessors: before "{", "}" or an effect, or alone on the line.
ACCESSOR = _w("get set borrow mutate read modify")

# Only as "modifier(argument)".
MODIFIER_ARG = _w("set safe unsafe")

# precedencegroup bodies.
PRECEDENCE_KEY = _w("associativity higherThan lowerThan assignment")
PRECEDENCE_VALUE = _w("left right none")

# "@available(*, deprecated)"
AVAILABILITY_FLAG = _w("deprecated unavailable noasync")
PLATFORMS = _w("""
    iOS macOS tvOS watchOS visionOS anyAppleOS macCatalyst iOSApplicationExtension
    macOSApplicationExtension tvOSApplicationExtension watchOSApplicationExtension
    visionOSApplicationExtension""")

# "#if" conditions, when followed by "(".
CONDITIONS = _w("""
    swift compiler canImport os arch targetEnvironment hasFeature hasAttribute""")

# "[3 of Int]" and "using @MainActor" have rules of their own.
SPECIAL = _w("of using")

# Handled by the generic "@name" rule.
AS_ATTRIBUTE = _w("""
    _backDeploy _compilerInitialized _documentation _dynamicReplacement _effects
    _implements _noMetadata _opaqueReturnTypeOf _originallyDefinedIn _specialize
    _spi_available abi attached autoclosure available backDeployed convention derivative
    differentiable differentiable dynamicMemberLookup escaping exported freestanding
    noDerivative noescape objc preconcurrency retroactive specialized spi transpose
    unchecked""")

# Coloured by the generic "upper-case name is a type" rule.
AS_TYPE = _w("""
    _BridgeObject _Class _NativeClass _NativeRefCountedObject _PackageDescription
    _RefCountedObject _Trivial _TrivialAtMost _TrivialStride _UnknownLayout Sendable""")

# Names that only have meaning as an argument inside an attribute, lifetime or directive.
# Xcode and most editors leave them plain; so do we.
PLAIN = _w("""
    _forward _underlyingVersion _version accesses availability before block dependsOn file
    forward initializes introduced kind line linear message metadata module obsoleted
    renamed reverse spiModule target then visibility wrt""")

ALL = set().union(RESERVED, VALUES, AFTER_DOT, UNIQUE, MODIFIER, SPECIFIER, FIXITY, OPAQUE,
                  ACCESSOR, MODIFIER_ARG, PRECEDENCE_KEY, PRECEDENCE_VALUE,
                  AVAILABILITY_FLAG, CONDITIONS, SPECIAL, AS_ATTRIBUTE, AS_TYPE, PLAIN)
